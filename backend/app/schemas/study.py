from typing import Literal
from uuid import UUID

from pydantic import BaseModel


class DicomSeriesInfo(BaseModel):
    series_number: int | None = None
    image_count: int
    rows: int
    columns: int


class StudyInfo(BaseModel):
    modality: Literal["MR"] = "MR"
    series_count: int
    image_count: int
    series: list[DicomSeriesInfo]


class AnalysisResult(BaseModel):
    status: Literal["unavailable"] = "unavailable"
    classification: str | None = None
    confidence: float | None = None
    reason: str


class StudyAnalysisResponse(BaseModel):
    study: StudyInfo
    analysis: AnalysisResult
    disclaimer: str


class SavedStudyAnalysisResponse(StudyAnalysisResponse):
    study_id: UUID