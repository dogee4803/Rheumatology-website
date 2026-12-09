from app.schemas.study import (
    AnalysisResult,
    StudyAnalysisResponse,
)
from app.services.dicom import DicomService


MEDICAL_DISCLAIMER = (
    "Это автоматический анализ снимков. "
    "Результат не является диагностикой "
    "или медицинской рекомендацией. "
    "Интерпретацию исследования обсудите с врачом"
)


class AnalysisService:
    def __init__(self):
        self.dicom_service = DicomService()

    def analyze(
        self,
        files: list[bytes],
    ) -> StudyAnalysisResponse:
        study = self.dicom_service.inspect(files)

        # TODO: Integrate the trained ML model
        # after receiving its input/output contract.

        analysis = AnalysisResult(
            status="unavailable",
            classification=None,
            confidence=None,
            reason="ML model is not connected",
        )

        return StudyAnalysisResponse(
            study=study,
            analysis=analysis,
            disclaimer=MEDICAL_DISCLAIMER,
        )
