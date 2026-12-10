from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.models.enums import ConsentType


class ConsentDocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    type: ConsentType
    version: str
    content: str


class AcceptConsentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    document_id: UUID


class UserConsentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    document_id: UUID
    accepted_at: datetime
    revoked_at: datetime | None


class ConsentStatusResponse(BaseModel):
    document: ConsentDocumentResponse
    accepted: bool
    accepted_at: datetime | None = None


class RevokeConsentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    document_id: UUID