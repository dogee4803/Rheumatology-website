from app.api import screening
from app.core.config import settings
from fastapi import FastAPI

app = FastAPI(
    title=settings.PROJECT_NAME,
    description=(
        "API медицинской информационной системы "
        "для анализа МРТ при сакроилеите"
    ),
    version=settings.PROJECT_VERSION,
    debug=settings.DEBUG,
)

# Legacy screening endpoints
app.include_router(screening.router, prefix="/api")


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
