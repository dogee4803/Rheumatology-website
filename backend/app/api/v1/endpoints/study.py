from typing import Annotated

from fastapi import (
    APIRouter,
    File,
    HTTPException,
    UploadFile,
    status,
)
from pydantic import WithJsonSchema
from starlette.concurrency import run_in_threadpool

from app.api.dependencies import ConsentedPatient
from app.schemas.study import StudyAnalysisResponse
from app.services.analysis import AnalysisService
from app.services.dicom import DicomValidationError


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
    response_model=StudyAnalysisResponse,
)
async def analyze_study(
    current_user: ConsentedPatient,
    files: Annotated[list[DicomUploadFile], File()],
) -> StudyAnalysisResponse:
    try:
        if len(files) > MAX_FILES:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail="Too many DICOM files",
            )

        contents = []
        total_size = 0

        for file in files:
            content = await file.read(MAX_FILE_SIZE + 1)

            if len(content) > MAX_FILE_SIZE:
                raise HTTPException(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    detail="DICOM file is too large",
                )

            total_size += len(content)

            if total_size > MAX_TOTAL_SIZE:
                raise HTTPException(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    detail="Study is too large",
                )

            contents.append(content)

        service = AnalysisService()

        return await run_in_threadpool(
            service.analyze,
            contents,
        )

    except DicomValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from None

    finally:
        for file in files:
            await file.close()
