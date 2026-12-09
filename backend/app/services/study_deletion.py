import logging
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.repositories.study import StudyRepository
from app.services.storage import (
    DicomStorageService,
    StorageError,
)
from app.services.study_history import StudyNotFoundError


logger = logging.getLogger(__name__)


class StudyDeletionService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repository = StudyRepository(session)
        self.storage_service = DicomStorageService()

    async def delete_study(
        self,
        user_id: UUID,
        study_id: UUID,
    ) -> None:
        study = await self.repository.get_for_deletion(
            study_id=study_id,
            user_id=user_id,
        )

        if study is None:
            raise StudyNotFoundError

        storage_keys = [
            instance.storage_key
            for series in study.series
            for instance in series.instances
        ]

        try:
            await self.repository.delete(study)
            await self.session.commit()

        except Exception:
            await self.session.rollback()
            raise

        await run_in_threadpool(
            self._delete_files,
            storage_keys,
        )

    def _delete_files(
        self,
        storage_keys: list[str],
    ) -> None:
        failed_count = 0

        for storage_key in storage_keys:
            try:
                self.storage_service.delete(
                    storage_key
                )

                self.storage_service.remove_empty_directories(
                    storage_key
                )

            except (StorageError, OSError):
                failed_count += 1

        if failed_count:
            logger.error(
                "DICOM storage cleanup incomplete: "
                "%d files require cleanup",
                failed_count,
            )
