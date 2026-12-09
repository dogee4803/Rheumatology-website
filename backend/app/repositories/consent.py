from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.consent import ConsentDocument, UserConsent


class ConsentRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_active_documents(
        self,
    ) -> list[ConsentDocument]:
        statement = (
            select(ConsentDocument)
            .where(ConsentDocument.is_active.is_(True))
            .order_by(ConsentDocument.type)
        )

        result = await self.session.scalars(statement)

        return list(result.all())

    async def get_active_document(
        self,
        document_id: UUID,
    ) -> ConsentDocument | None:
        statement = (
            select(ConsentDocument)
            .where(
                ConsentDocument.id == document_id,
                ConsentDocument.is_active.is_(True),
            )
            .with_for_update(read=True)
        )

        result = await self.session.execute(statement)

        return result.scalar_one_or_none()

    async def get_active_consent(
        self,
        user_id: UUID,
        document_id: UUID,
    ) -> UserConsent | None:
        statement = select(UserConsent).where(
            UserConsent.user_id == user_id,
            UserConsent.document_id == document_id,
            UserConsent.revoked_at.is_(None),
        )

        result = await self.session.execute(statement)

        return result.scalar_one_or_none()

    async def get_user_consents(
        self,
        user_id: UUID,
    ) -> list[UserConsent]:
        statement = (
            select(UserConsent)
            .where(
                UserConsent.user_id == user_id,
                UserConsent.revoked_at.is_(None),
            )
        )

        result = await self.session.scalars(statement)

        return list(result.all())

    async def accept(
        self,
        user_id: UUID,
        document_id: UUID,
    ) -> UserConsent:
        statement = (
            insert(UserConsent)
            .values(
                user_id=user_id,
                document_id=document_id,
            )
            .on_conflict_do_nothing(
                index_elements=[
                    UserConsent.user_id,
                    UserConsent.document_id,
                ],
                index_where=UserConsent.revoked_at.is_(None),
            )
        )

        await self.session.execute(statement)

        consent = await self.get_active_consent(
            user_id=user_id,
            document_id=document_id,
        )

        if consent is None:
            raise RuntimeError("Consent is no longer active")

        return consent

    async def revoke(
        self,
        user_id: UUID,
        document_id: UUID,
    ) -> None:
        statement = (
            update(UserConsent)
            .where(
                UserConsent.user_id == user_id,
                UserConsent.document_id == document_id,
                UserConsent.revoked_at.is_(None),
            )
            .values(revoked_at=func.now())
        )

        await self.session.execute(statement)
