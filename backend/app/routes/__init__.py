"""API route registration for SpeechFlow AI."""

from fastapi import APIRouter

from app.routes.health import router as health_router
from app.routes.transcriptions import router as transcriptions_router

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(transcriptions_router)

__all__ = ["api_router"]
