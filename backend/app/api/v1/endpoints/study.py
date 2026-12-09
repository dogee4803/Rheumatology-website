from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Response,
    UploadFile,
    status,
)
from pydantic import WithJsonSchema
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.api.dependencies import ConsentedPatient
from app.db.database import get_db
from app.schemas.study import SavedStudyAnalysisResponse
from app.services.dicom import DicomValidationError
from app.services.rendering import DicomRenderingService
from app.services.storage import StorageError
from app.services.study import (
    StudyAlreadyExistsError,
    StudyService,
)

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
