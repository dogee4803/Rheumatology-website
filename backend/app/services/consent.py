from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.consent import ConsentDocument, UserConsent
from app.models.enums import ConsentType
from app.repositories.consent import ConsentRepository
from app.schemas.consent import (
    ConsentDocumentResponse,
    ConsentStatusResponse,
)


REQUIRED_CONSENT_TYPES = frozenset({
    ConsentType.user_agreement,
    ConsentType.personal_data_consent,
    ConsentType.medical_disclaimer,
})


class ConsentDocumentNotFoundError(Exception):
    """Raised when an active consent document is not found."""


class ConsentService:
    def __init__(self, session: AsyncSession):
        self.repository = ConsentRepository(session)

    async def get_documents(self) -> list[ConsentDocument]:
        return await self.repository.get_active_documents()

    async def get_status(
        self,
        user_id: UUID,
    ) -> list[ConsentStatusResponse]:
        documents = await self.repository.get_active_documents()
        consents = await self.repository.get_user_consents(user_id)

        accepted_documents = {
            consent.document_id: consent
            for consent in consents
        }

        result = []

        for document in documents:
            consent = accepted_documents.get(document.id)

            result.append(
                ConsentStatusResponse(
                    document=ConsentDocumentResponse.model_validate(
                        document
                    ),
                    accepted=consent is not None,
                    accepted_at=(
                        consent.accepted_at
                        if consent is not None
                        else None
                    ),
                )
            )

        return result

    async def accept(
        self,
        user_id: UUID,
        document_id: UUID,
    ) -> UserConsent:
        document = await self.repository.get_active_document(
            document_id
        )

        if document is None:
            raise ConsentDocumentNotFoundError

        return await self.repository.accept(
            user_id=user_id,
            document_id=document.id,
        )

    async def revoke(
        self,
        user_id: UUID,
        document_id: UUID,
    ) -> None:
        await self.repository.revoke(
            user_id=user_id,
            document_id=document_id,
        )

    async def has_required_consents(
        self,
        user_id: UUID,
    ) -> bool:
        statuses = await self.get_status(user_id)

        accepted_types = {
            item.document.type
            for item in statuses
            if item.accepted
        }

        return REQUIRED_CONSENT_TYPES.issubset(
            accepted_types
        )
