from app.api.v1.endpoints import auth, consent, study
from fastapi import APIRouter

api_router = APIRouter()

api_router.include_router(auth.router)
api_router.include_router(consent.router)
api_router.include_router(study.router)