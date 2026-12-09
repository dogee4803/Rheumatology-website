from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.study import Study


class StudyRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_by_dicom_uid(
        self,
        user_id: UUID,
        study_instance_uid: str,
    ) -> Study | None:
        statement = select(Study).where(
            Study.user_id == user_id,
            Study.study_instance_uid == study_instance_uid,
        )

        result = await self.session.execute(statement)

        return result.scalar_one_or_none()

    async def create(self, study: Study) -> Study:
        self.session.add(study)

        await self.session.flush()

        return study

    async def get_by_id(
        self,
        study_id: UUID,
        user_id: UUID,
    ) -> Study | None:
        statement = select(Study).where(
            Study.id == study_id,
            Study.user_id == user_id,
        )

        result = await self.session.execute(statement)

        return result.scalar_one_or_none()
