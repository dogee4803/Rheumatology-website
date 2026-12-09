from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api.v1.router import api_router
from app.core.config import settings

app = FastAPI(
    title=settings.PROJECT_NAME,
    description=(
        "API медицинской информационной системы для анализа МРТ при сакроилеите"
    ),
    version=settings.PROJECT_VERSION,
    debug=settings.DEBUG,
)

app.include_router(
    api_router,
    prefix=settings.API_V1_PREFIX,
)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    request: Request,
    exc: RequestValidationError,
) -> JSONResponse:
    errors = [
        {
            "loc": error["loc"],
            "msg": error["msg"],
            "type": error["type"],
        }
        for error in exc.errors()
    ]

    return JSONResponse(
        status_code=422,
        content={"detail": errors},
    )


@app.get("/", tags=["System"])
def read_root():
    return {
        "status": "ok",
        "message": "API is running",
    }


@app.get("/health", tags=["System"])
def health_check():
    return {
        "status": "ok",
        "version": settings.PROJECT_VERSION,
    }
