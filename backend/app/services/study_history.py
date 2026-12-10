from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.models.study import Study
from app.repositories.study import StudyRepository
from app.schemas.study import (
    DicomInstanceResponse,
    DicomSeriesResponse,
    StudyDetailResponse,
    StudyListItem,
    StudyListResponse,
)
from app.services.analysis import MEDICAL_DISCLAIMER
from app.services.rendering import DicomRenderingService
from app.services.storage import DicomStorageService


class StudyNotFoundError(Exception):
    pass


class DicomInstanceNotFoundError(Exception):
    pass


class StudyHistoryService:
    def __init__(self, session: AsyncSession):
        self.repository = StudyRepository(session)
        self.storage_service = DicomStorageService()
        self.rendering_service = DicomRenderingService()

    async def list_studies(
        self,
        user_id: UUID,
        limit: int = 20,
        offset: int = 0,
    ) -> StudyListResponse:
        rows = await self.repository.list_by_user(
            user_id=user_id,
            limit=limit,
            offset=offset,
        )

        total = await self.repository.count_by_user(
            user_id=user_id,
        )

        items = [
            self._build_list_item(
                study=study,
                series_count=series_count,
                image_count=image_count,
            )
            for study, series_count, image_count in rows
        ]

        return StudyListResponse(
            items=items,
            total=total,
            limit=limit,
            offset=offset,
        )

    async def get_study(
        self,
        user_id: UUID,
        study_id: UUID,
    ) -> StudyDetailResponse:
        study = await self.repository.get_with_series(
            study_id=study_id,
            user_id=user_id,
        )

        if study is None:
            raise StudyNotFoundError

        series = self._build_series(study)

        summary = self._build_list_item(
            study=study,
            series_count=len(series),
            image_count=sum(
                item.image_count for item in series
            ),
        )

        return StudyDetailResponse(
            **summary.model_dump(),
            series=series,
            disclaimer=MEDICAL_DISCLAIMER,
        )

    async def get_series(
        self,
        user_id: UUID,
        study_id: UUID,
    ) -> list[DicomSeriesResponse]:
        study = await self.repository.get_with_series(
            study_id=study_id,
            user_id=user_id,
        )

        if study is None:
            raise StudyNotFoundError

        return self._build_series(study)

    async def render_instance(
        self,
        user_id: UUID,
        study_id: UUID,
        instance_id: UUID,
    ) -> bytes:
        instance = await self.repository.get_instance(
            user_id=user_id,
            study_id=study_id,
            instance_id=instance_id,
        )

        if instance is None:
            raise DicomInstanceNotFoundError

        content = await run_in_threadpool(
            self.storage_service.read,
            instance.storage_key,
            expected_checksum=instance.checksum_sha256,
        )

        return await run_in_threadpool(
            self.rendering_service.render_png,
            content,
        )

    @staticmethod
    def _build_list_item(
        study: Study,
        series_count: int,
        image_count: int,
    ) -> StudyListItem:
        return StudyListItem(
            id=study.id,
            modality=study.modality,
            status=study.status,
            series_count=series_count,
            image_count=image_count,
            created_at=study.created_at,
            updated_at=study.updated_at,
        )

    @staticmethod
    def _build_series(
        study: Study,
    ) -> list[DicomSeriesResponse]:
        result = []

        sorted_series = sorted(
            study.series,
            key=lambda item: (
                item.series_number is None,
                item.series_number or 0,
                str(item.id),
            ),
        )

        for series in sorted_series:
            sorted_instances = sorted(
                series.instances,
                key=lambda item: (
                    item.instance_number is None,
                    item.instance_number or 0,
                    str(item.id),
                ),
            )

            instances = [
                DicomInstanceResponse.model_validate(
                    instance
                )
                for instance in sorted_instances
            ]

            result.append(
                DicomSeriesResponse(
                    id=series.id,
                    series_number=series.series_number,
                    image_count=len(instances),
                    instances=instances,
                )
            )

        return result
