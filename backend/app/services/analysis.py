
from app.schemas.study import (
    AnalysisResult,
    StudyAnalysisResponse,
)
from app.services.dicom import DicomService

from app.ml.contracts import UnavailableResult
from app.ml.dicom_loader import DicomLoader
from app.ml.errors import UnsupportedInputError
from app.ml.pipeline import MLPipeline


MEDICAL_DISCLAIMER = (
    "Это автоматический анализ снимков. "
    "Результат не является диагностикой "
    "или медицинской рекомендацией. "
    "Интерпретацию исследования обсудите с врачом"
)


ERROR_MESSAGES = {
    "model_not_configured": "ML model is not connected",
    "unsupported_input": "Study is incompatible with the model",
    "inference_failed": "ML analysis failed",
    "indeterminate_result": "ML analysis is inconclusive",
    "invalid_output": "Invalid ML analysis result",
}


class AnalysisService:

    def __init__(
        self,
        ml_pipeline: MLPipeline | None = None,
    ):
        self.dicom_service = DicomService()
        self.ml_pipeline = ml_pipeline

    def analyze(
        self,
        files: list[bytes],
    ) -> StudyAnalysisResponse:

        study = self.dicom_service.inspect(files)

        analysis = self._run_analysis(files)

        return StudyAnalysisResponse(
            study=study,
            analysis=analysis,
            disclaimer=MEDICAL_DISCLAIMER,
        )

    def _run_analysis(
        self,
        files: list[bytes],
    ) -> AnalysisResult:

        # Preserve default backend behavior.
        if self.ml_pipeline is None:
            return self._unavailable(
                "ML model is not connected"
            )

        try:
            ml_input = DicomLoader().load(files)

        except UnsupportedInputError:
            return self._unavailable(
                ERROR_MESSAGES["unsupported_input"]
            )

        result = self.ml_pipeline.analyze(ml_input)

        if isinstance(result, UnavailableResult):
            return self._unavailable(
                ERROR_MESSAGES[result.error_code]
            )

        # Successful experimental predictions must not
        # be exposed through the patient-facing API.
        return self._unavailable(
            "ML result is not approved for patient-facing use"
        )

    @staticmethod
    def _unavailable(
        reason: str,
    ) -> AnalysisResult:

        return AnalysisResult(
            status="unavailable",
            classification=None,
            confidence=None,
            reason=reason,
        )
