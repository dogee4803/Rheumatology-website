from uuid import UUID

from sqlalchemy import distinct, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.study import DicomInstance, DicomSeries, Study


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

    async def list_by_user(
        self,
        user_id: UUID,
        limit: int,
        offset: int,
    ) -> list:
        statement = (
            select(
                Study,
                func.count(
                    distinct(DicomSeries.id)
                ).label("series_count"),
                func.count(
                    DicomInstance.id
                ).label("image_count"),
            )
            .outerjoin(
                DicomSeries,
                DicomSeries.study_id == Study.id,
            )
            .outerjoin(
                DicomInstance,
                DicomInstance.series_id == DicomSeries.id,
            )
            .where(Study.user_id == user_id)
            .group_by(Study.id)
            .order_by(
                Study.created_at.desc(),
                Study.id.desc(),
            )
            .limit(limit)
            .offset(offset)
        )

        result = await self.session.execute(statement)

        return list(result.all())

    async def count_by_user(
        self,
        user_id: UUID,
    ) -> int:
        statement = (
            select(func.count(Study.id))
            .where(Study.user_id == user_id)
        )

        result = await self.session.execute(statement)

        return result.scalar_one()

    async def get_with_series(
        self,
        study_id: UUID,
        user_id: UUID,
    ) -> Study | None:
        statement = (
            select(Study)
            .where(
                Study.id == study_id,
                Study.user_id == user_id,
            )
            .options(
                selectinload(Study.series)
                .selectinload(DicomSeries.instances)
            )
        )

        result = await self.session.execute(statement)

        return result.scalar_one_or_none()

    async def get_instance(
        self,
        user_id: UUID,
        study_id: UUID,
        instance_id: UUID,
    ) -> DicomInstance | None:
        statement = (
            select(DicomInstance)
            .join(
                DicomSeries,
                DicomInstance.series_id == DicomSeries.id,
            )
            .join(
                Study,
                DicomSeries.study_id == Study.id,
            )
            .where(
                Study.user_id == user_id,
                Study.id == study_id,
                DicomInstance.id == instance_id,
            )
        )

        result = await self.session.execute(statement)

        return result.scalar_one_or_none()

    async def get_for_deletion(
        self,
        study_id: UUID,
        user_id: UUID,
    ) -> Study | None:
        statement = (
            select(Study)
            .where(
                Study.id == study_id,
                Study.user_id == user_id,
            )
            .options(
                selectinload(Study.series)
                .selectinload(DicomSeries.instances)
            )
            .with_for_update()
        )

        result = await self.session.execute(statement)

        return result.scalar_one_or_none()

    async def delete(self, study: Study) -> None:
        await self.session.delete(study)
        await self.session.flush()
