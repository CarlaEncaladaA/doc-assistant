"""Main API routes - combines all route modules."""
from fastapi import APIRouter

from .basic_routes import router as basic_router
from .chat_routes import router as chat_router
from .document_routes import router as document_router

# Create main router that includes all sub-routers
router = APIRouter()

# Include all route modules
router.include_router(basic_router, tags=["basic"])
router.include_router(chat_router, prefix="", tags=["chats"])
router.include_router(document_router, prefix="", tags=["documents"])
