
import logging

from pydantic import TypeAdapter, ValidationError

from app.ml.adapter import ModelAdapter
from app.ml.contracts import (
    CompletedResult,
    MLResult,
    UnavailableResult,
)
from app.ml.errors import (
    IndeterminateResultError,
    UnsupportedInputError,
)
from app.ml.inputs import StudyInput


logger = logging.getLogger(__name__)


def _log_unavailable(result: UnavailableResult) -> UnavailableResult:
    # Never include exception text, traceback, model payload or DICOM metadata.
    if result.error_code != "model_not_configured":
        logger.warning("ML analysis unavailable: %s", result.error_code)
    return result


class MLPipeline:
    def __init__(self, adapter: ModelAdapter):
        self.adapter = adapter
        self.result_validator = TypeAdapter(MLResult)

    def analyze(self, study: StudyInput) -> MLResult:

        # 1. Запуск модели
        try:
            raw_result = self.adapter.analyze(study)

        except UnsupportedInputError:
            return _log_unavailable(UnavailableResult(
                error_code="unsupported_input"
            ))

        except IndeterminateResultError:
            return _log_unavailable(UnavailableResult(
                error_code="indeterminate_result"
            ))

        except Exception:
            return _log_unavailable(UnavailableResult(
                error_code="inference_failed"
            ))

        # 2. Проверка структуры результата
        try:
            if isinstance(
                raw_result,
                (CompletedResult, UnavailableResult),
            ):
                raw_result = raw_result.model_dump()

            result = self.result_validator.validate_python(
                raw_result
            )

        except (ValidationError, ValueError, TypeError):
            return _log_unavailable(UnavailableResult(
                error_code="invalid_output"
            ))

        # 3. Проверка привязки к исходным срезам
        if isinstance(result, CompletedResult):
            if not self._validate_geometry(study, result):
                return _log_unavailable(UnavailableResult(
                    error_code="invalid_output"
                ))

        if isinstance(result, UnavailableResult):
            return _log_unavailable(result)

        return result

    @staticmethod
    def _validate_geometry(
        study: StudyInput,
        result: CompletedResult,
    ) -> bool:

        frames = {
            (frame.series_uid, frame.sop_instance_uid): frame
            for frame in study.frames
        }

        for finding in result.findings:
            mask = finding.mask

            frame = frames.get(
                (mask.series_uid, mask.sop_instance_uid)
            )

            if frame is None:
                return False

            if mask.rows != frame.rows:
                return False

            if mask.columns != frame.columns:
                return False

        return True
