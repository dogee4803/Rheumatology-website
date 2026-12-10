import uuid

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.models.enums import StudyStatus
from app.models.study import DicomInstance, DicomSeries, Study
from app.repositories.study import StudyRepository
from app.schemas.study import SavedStudyAnalysisResponse
from app.services.analysis import AnalysisService
from app.services.dicom import DicomService
from app.services.storage import DicomStorageService, StorageError


class StudyAlreadyExistsError(Exception):
    pass


class StudyService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repository = StudyRepository(session)
        self.dicom_service = DicomService()
        self.storage_service = DicomStorageService()
        self.analysis_service = AnalysisService()

    async def create_and_analyze(
        self,
        user_id: uuid.UUID,
        files: list[bytes],
    ) -> SavedStudyAnalysisResponse:
        analysis = await run_in_threadpool(
            self.analysis_service.analyze,
            files,
        )

        datasets = await run_in_threadpool(
            lambda: [
                self.dicom_service.parse(content)
                for content in files
            ]
        )

        study_uid = str(
            datasets[0].StudyInstanceUID
        )

        existing_study = (
            await self.repository.get_by_dicom_uid(
                user_id=user_id,
                study_instance_uid=study_uid,
            )
        )

        if existing_study is not None:
            raise StudyAlreadyExistsError

        study = Study(
            id=uuid.uuid4(),
            user_id=user_id,
            study_instance_uid=study_uid,
            modality="MR",
            status=StudyStatus.processing,
            series=[],
        )

        series_map: dict[str, DicomSeries] = {}
        saved_keys: list[str] = []

        try:
            await self.repository.create(study)

            for dataset, content in zip(
                datasets,
                files,
                strict=True,
            ):
                series_uid = str(
                    dataset.SeriesInstanceUID
                )

                if series_uid not in series_map:
                    series_number = dataset.get(
                        "SeriesNumber"
                    )

                    series = DicomSeries(
                        id=uuid.uuid4(),
                        series_instance_uid=series_uid,
                        series_number=(
                            int(series_number)
                            if series_number is not None
                            else None
                        ),
                        instances=[],
                    )

                    study.series.append(series)
                    series_map[series_uid] = series

                series = series_map[series_uid]

                instance_id = uuid.uuid4()

                stored = await run_in_threadpool(
                    self.storage_service.save,
                    user_id=user_id,
                    study_id=study.id,
                    series_id=series.id,
                    instance_id=instance_id,
                    content=content,
                )

                saved_keys.append(
                    stored.storage_key
                )

                instance_number = dataset.get(
                    "InstanceNumber"
                )

                instance = DicomInstance(
                    id=instance_id,
                    sop_instance_uid=str(
                        dataset.SOPInstanceUID
                    ),
                    instance_number=(
                        int(instance_number)
                        if instance_number is not None
                        else None
                    ),
                    rows=int(dataset.Rows),
                    columns=int(dataset.Columns),
                    storage_key=stored.storage_key,
                    file_size=stored.file_size,
                    checksum_sha256=stored.checksum_sha256,
                )

                series.instances.append(instance)

            study.status = StudyStatus.unavailable

            response = SavedStudyAnalysisResponse(
                study_id=study.id,
                **analysis.model_dump(),
            )

            await self.session.commit()

        except IntegrityError:
            await self.session.rollback()
            await self._cleanup_files(saved_keys)

            existing_study = (
                await self.repository.get_by_dicom_uid(
                    user_id=user_id,
                    study_instance_uid=study_uid,
                )
            )

            if existing_study is not None:
                raise StudyAlreadyExistsError from None

            raise

        except Exception:
            await self.session.rollback()
            await self._cleanup_files(saved_keys)
            raise

        return response

    async def _cleanup_files(
        self,
        storage_keys: list[str],
    ) -> None:
        for storage_key in reversed(storage_keys):
            try:
                await run_in_threadpool(
                    self.storage_service.delete,
                    storage_key,
                )
            except StorageError:
                # TODO: register failed cleanup
                # for subsequent reconciliation.
                continue
