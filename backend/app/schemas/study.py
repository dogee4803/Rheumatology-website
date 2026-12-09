from datetime import datetime
from typing import Literal
from uuid import UUID

from app.models.enums import StudyStatus
from pydantic import BaseModel, ConfigDict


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


class StudyListItem(BaseModel):
    id: UUID
    modality: str
    status: StudyStatus
    series_count: int
    image_count: int
    created_at: datetime
    updated_at: datetime


class StudyListResponse(BaseModel):
    items: list[StudyListItem]
    total: int
    limit: int
    offset: int


class DicomInstanceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    instance_number: int | None
    rows: int
    columns: int
    file_size: int


class DicomSeriesResponse(BaseModel):
    id: UUID
    series_number: int | None
    image_count: int
    instances: list[DicomInstanceResponse]


class StudyDetailResponse(StudyListItem):
    series: list[DicomSeriesResponse]
    disclaimer: str
