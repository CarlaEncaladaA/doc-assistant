"""
Global Folder API Routes
Endpoints for configuring and managing the global document folder
"""

from typing import Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from ..services.global_folder_service import GlobalFolderService


router = APIRouter()
global_folder_service = GlobalFolderService()


class SetGlobalFolderRequest(BaseModel):
    """Request model for setting global folder"""
    folder_path: str
    force_reindex: bool = False


class GlobalFolderConfigResponse(BaseModel):
    """Response model for global folder configuration"""
    folder_path: Optional[str] = None
    enabled: bool = False
    indexed_at: Optional[str] = None
    total_documents: int = 0
    total_chunks: int = 0
    status: str = "not_configured"  # "ready", "indexing", "error", "not_configured"


class IndexResultResponse(BaseModel):
    """Response model for indexing operations"""
    folder_path: str
    added: int
    skipped: int
    errors: int
    total_documents: int
    total_chunks: int


@router.post("/settings/global-folder", response_model=IndexResultResponse)
async def set_global_folder(request: SetGlobalFolderRequest):
    """
    Configure and index the global folder.

    This will:
    1. Validate the folder path
    2. Discover all PDF files
    3. Index them in the global vector store
    4. Save configuration

    Args:
        request: Contains folder_path and optional force_reindex flag

    Returns:
        IndexResultResponse with indexing statistics

    Raises:
        HTTPException 400: If folder is invalid or inaccessible
        HTTPException 500: If indexing fails
    """
    try:
        result = global_folder_service.set_global_folder(
            folder_path=request.folder_path,
            force_reindex=request.force_reindex
        )
        return IndexResultResponse(**result)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error configuring global folder: {str(e)}"
        )


@router.get("/settings/global-folder", response_model=GlobalFolderConfigResponse)
async def get_global_folder_config():
    """
    Get current global folder configuration.

    Returns:
        GlobalFolderConfigResponse with current configuration
        or default values if not configured
    """
    try:
        config = global_folder_service.get_global_folder_config()

        if not config:
            return GlobalFolderConfigResponse(
                folder_path=None,
                enabled=False,
                indexed_at=None,
                total_documents=0,
                total_chunks=0,
                status="not_configured"
            )

        stats = config.get("stats", {})
        return GlobalFolderConfigResponse(
            folder_path=config.get("folder_path"),
            enabled=config.get("enabled", False),
            indexed_at=config.get("indexed_at"),
            total_documents=stats.get("total_documents", 0),
            total_chunks=stats.get("total_chunks", 0),
            status="ready" if config.get("enabled") else "not_configured"
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error fetching global folder config: {str(e)}"
        )


@router.post("/settings/global-folder/reindex", response_model=IndexResultResponse)
async def reindex_global_folder():
    """
    Reindex the global folder.

    This will re-process all PDFs in the currently configured folder,
    even if they were previously indexed.

    Returns:
        IndexResultResponse with indexing statistics

    Raises:
        HTTPException 400: If no folder is configured
        HTTPException 500: If reindexing fails
    """
    try:
        config = global_folder_service.get_global_folder_config()

        if not config or not config.get("enabled"):
            raise HTTPException(
                status_code=400,
                detail="No global folder configured. Please configure a folder first."
            )

        folder_path = config.get("folder_path")
        if not folder_path:
            raise HTTPException(
                status_code=400,
                detail="Invalid configuration: folder_path is missing"
            )

        # Reindex with force_reindex=True
        result = global_folder_service.set_global_folder(
            folder_path=folder_path,
            force_reindex=True
        )
        return IndexResultResponse(**result)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error reindexing global folder: {str(e)}"
        )


@router.delete("/settings/global-folder")
async def remove_global_folder():
    """
    Remove global folder configuration.

    This will:
    1. Delete all vector stores for global documents
    2. Remove configuration file
    3. Note: The original PDF files are NOT deleted

    Returns:
        Success message

    Raises:
        HTTPException 500: If removal fails
    """
    try:
        success = global_folder_service.remove_global_folder()

        if success:
            return {
                "success": True,
                "message": "Global folder configuration removed successfully"
            }
        else:
            raise HTTPException(
                status_code=500,
                detail="Failed to remove global folder configuration"
            )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error removing global folder: {str(e)}"
        )
