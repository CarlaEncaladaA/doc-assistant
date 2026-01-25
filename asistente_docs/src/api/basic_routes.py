"""Basic API routes for the Document Assistant."""
from fastapi import APIRouter, HTTPException

from ..core.config import settings
from ..models import HealthResponse

router = APIRouter()


@router.get("/")
async def root():
    """Root endpoint returning API status."""
    return {"message": "Asistente de Documentos API funcionando ✅"}


@router.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint."""
    return HealthResponse(
        status="healthy",
        version="1.0.0",
        services={
            "llm": "available" if settings.LLM_ENABLED else "disabled",
            "vector_store": "available",
            "chat_storage": settings.CHAT_STORAGE,
        }
    )


@router.post("/reset")
async def reset_application():
    """Reset the application state."""
    # This would typically clear caches, reset sessions, etc.
    return {"message": "Application reset successfully"}


@router.post("/sessions/{session_id}/reset")
async def reset_session(session_id: str):
    """Reset a specific session."""
    # This would typically clear session-specific data
    return {"message": f"Session {session_id} reset successfully"}