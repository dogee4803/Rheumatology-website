from typing import Annotated
from uuid import UUID

from app.api.dependencies import (
    ConsentedPatient,
    PatientUser,
)
from app.db.database import get_db
from app.schemas.study import (
    DicomSeriesResponse,
    SavedStudyAnalysisResponse,
    StudyDetailResponse,
    StudyListResponse,
)
from app.services.dicom import DicomValidationError
from app.services.rendering import DicomRenderingService
from app.services.storage import StorageError
from app.services.study import (
    StudyAlreadyExistsError,
    StudyService,
)
from app.services.study_deletion import StudyDeletionService
from app.services.study_history import (
    DicomInstanceNotFoundError,
    StudyHistoryService,
    StudyNotFoundError,
)
from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Query,
    Response,
    UploadFile,
    status,
)
from pydantic import WithJsonSchema
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

router = APIRouter(
    prefix="/studies",
    tags=["Studies"],
)

MAX_FILES = 128
MAX_FILE_SIZE = 16 * 1024 * 1024
MAX_TOTAL_SIZE = 128 * 1024 * 1024

DicomUploadFile = Annotated[
    UploadFile,
    WithJsonSchema(
        {
            "type": "string",
            "format": "binary",
        }
    ),
]


@router.post(
    "/analyze",
    response_model=SavedStudyAnalysisResponse,
)
async def analyze_study(
    current_user: ConsentedPatient,
    session: Annotated[
        AsyncSession,
        Depends(get_db),
    ],
    files: Annotated[
        list[DicomUploadFile],
        File(),
    ],
    response: Response,
) -> SavedStudyAnalysisResponse:
    try:
        if len(files) > MAX_FILES:
            raise HTTPException(
                status_code=413,
                detail="Too many DICOM files",
            )

        contents = []
        total_size = 0

        for file in files:
            content = await file.read(
                MAX_FILE_SIZE + 1
            )

            if len(content) > MAX_FILE_SIZE:
                raise HTTPException(
                    status_code=413,
                    detail="DICOM file is too large",
                )

            total_size += len(content)

            if total_size > MAX_TOTAL_SIZE:
                raise HTTPException(
                    status_code=413,
                    detail="Study is too large",
                )

            contents.append(content)

        service = StudyService(session)

        result = await service.create_and_analyze(
            user_id=current_user.id,
            files=contents,
        )

        response.headers["Cache-Control"] = "no-store"

        return result

    except DicomValidationError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from None

    except StudyAlreadyExistsError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Study already exists",
        ) from None

    except StorageError:
        raise HTTPException(
            status_code=500,
            detail="Unable to store study",
        ) from None

    finally:
        for file in files:
            await file.close()


@router.post(
    "/preview",
    response_class=Response,
    responses={
        200: {
            "description": "Rendered DICOM slice",
            "content": {
                "image/png": {
                    "schema": {
                        "type": "string",
                        "format": "binary",
                    }
                }
            },
        }
    },
)
async def preview_study(
    current_user: ConsentedPatient,
    file: Annotated[DicomUploadFile, File()],
) -> Response:
    try:
        content = await file.read(
            MAX_FILE_SIZE + 1
        )

        if len(content) > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=413,
                detail="DICOM file is too large",
            )

        service = DicomRenderingService()

        png = await run_in_threadpool(
            service.render_png,
            content,
        )

        return Response(
            content=png,
            media_type="image/png",
            headers={
                "Cache-Control": "no-store",
                "Content-Disposition": (
                    'inline; filename="preview.png"'
                ),
                "X-Content-Type-Options": "nosniff",
            },
        )

    except DicomValidationError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from None

    finally:
        await file.close()


@router.get(
    "",
    response_model=StudyListResponse,
)
async def list_studies(
    current_user: ConsentedPatient,
    session: Annotated[
        AsyncSession,
        Depends(get_db),
    ],
    response: Response,
    limit: Annotated[
        int,
        Query(ge=1, le=100),
    ] = 20,
    offset: Annotated[
        int,
        Query(ge=0),
    ] = 0,
) -> StudyListResponse:
    service = StudyHistoryService(session)

    result = await service.list_studies(
        user_id=current_user.id,
        limit=limit,
        offset=offset,
    )

    response.headers["Cache-Control"] = "no-store"

    return result


@router.get(
    "/{study_id}",
    response_model=StudyDetailResponse,
)
async def get_study(
    study_id: UUID,
    current_user: ConsentedPatient,
    session: Annotated[
        AsyncSession,
        Depends(get_db),
    ],
    response: Response,
) -> StudyDetailResponse:
    service = StudyHistoryService(session)

    try:
        result = await service.get_study(
            user_id=current_user.id,
            study_id=study_id,
        )

    except StudyNotFoundError:
        raise HTTPException(
            status_code=404,
            detail="Study not found",
        ) from None

    response.headers["Cache-Control"] = "no-store"

    return result


@router.get(
    "/{study_id}/series",
    response_model=list[DicomSeriesResponse],
)
async def get_study_series(
    study_id: UUID,
    current_user: ConsentedPatient,
    session: Annotated[
        AsyncSession,
        Depends(get_db),
    ],
    response: Response,
) -> list[DicomSeriesResponse]:
    service = StudyHistoryService(session)

    try:
        result = await service.get_series(
            user_id=current_user.id,
            study_id=study_id,
        )

    except StudyNotFoundError:
        raise HTTPException(
            status_code=404,
            detail="Study not found",
        ) from None

    response.headers["Cache-Control"] = "no-store"

    return result


@router.get(
    "/{study_id}/instances/{instance_id}/preview",
    response_class=Response,
    responses={
        200: {
            "description": "Saved DICOM slice",
            "content": {
                "image/png": {
                    "schema": {
                        "type": "string",
                        "format": "binary",
                    }
                }
            },
        }
    },
)
async def get_instance_preview(
    study_id: UUID,
    instance_id: UUID,
    current_user: ConsentedPatient,
    session: Annotated[
        AsyncSession,
        Depends(get_db),
    ],
) -> Response:
    service = StudyHistoryService(session)

    try:
        png = await service.render_instance(
            user_id=current_user.id,
            study_id=study_id,
            instance_id=instance_id,
        )

    except DicomInstanceNotFoundError:
        raise HTTPException(
            status_code=404,
            detail="DICOM instance not found",
        ) from None

    except (StorageError, DicomValidationError):
        raise HTTPException(
            status_code=500,
            detail="Unable to render saved DICOM instance",
        ) from None

    return Response(
        content=png,
        media_type="image/png",
        headers={
            "Cache-Control": "no-store",
            "Content-Disposition": (
                'inline; filename="preview.png"'
            ),
            "X-Content-Type-Options": "nosniff",
        },
    )

@router.delete(
    "/{study_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
)
async def delete_study(
    study_id: UUID,
    current_user: PatientUser,
    session: Annotated[
        AsyncSession,
        Depends(get_db),
    ],
) -> Response:
    service = StudyDeletionService(session)

    try:
        await service.delete_study(
            user_id=current_user.id,
            study_id=study_id,
        )

    except StudyNotFoundError:
        raise HTTPException(
            status_code=404,
            detail="Study not found",
        ) from None

    return Response(
        status_code=status.HTTP_204_NO_CONTENT,
        headers={
            "Cache-Control": "no-store",
        },
    )
