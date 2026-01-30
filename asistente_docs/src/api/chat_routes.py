#src/api/chat_routes.py

"""Chat management routes for CRUD operations."""
from typing import Dict, Any

from fastapi import APIRouter, HTTPException

from ..core.chat_manager import ChatManager

router = APIRouter()
chat_manager = ChatManager()


@router.post("/chats", response_model=dict)
async def create_chat(payload: Dict[str, Any] = None):
    """Create a new chat."""
    title = payload.get("title", "Nuevo chat") if payload else "Nuevo chat"
    chat_id = chat_manager.create_chat(title)
    chat = chat_manager.get_chat(chat_id)
    if not chat:
        raise HTTPException(status_code=500, detail="Failed to create chat")
    return chat


@router.get("/chats", response_model=list)
async def list_chats():
    """List all chats."""
    return chat_manager.list_chats()


@router.get("/chats/{chat_id}", response_model=dict)
async def get_chat(chat_id: str):
    """Get a specific chat by ID."""
    chat = chat_manager.get_chat(chat_id)
    if not chat:
        raise HTTPException(status_code=404, detail="Chat not found")
    return chat


@router.patch("/chats/{chat_id}", response_model=dict)
async def rename_chat(chat_id: str, payload: Dict[str, Any]):
    """Rename a chat."""
    title = payload.get("title", "").strip()
    if not title:
        raise HTTPException(status_code=400, detail="Title is required")
    chat_manager.rename_chat(chat_id, title)
    chat = chat_manager.get_chat(chat_id)
    if not chat:
        raise HTTPException(status_code=404, detail="Chat not found")
    return chat


@router.post("/chats/{chat_id}/messages", response_model=dict)
def add_message(chat_id: str, message: Dict[str, Any]):
    """Add a message to a chat."""
    try:
        chat_manager.add_message(chat_id, message)
        return {"status": "success"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to add message: {str(e)}")


@router.delete("/chats/{chat_id}", response_model=dict)
async def delete_chat(chat_id: str):
    """Delete a chat."""
    success = chat_manager.delete_chat(chat_id)
    if not success:
        raise HTTPException(status_code=404, detail="Chat not found")
    return {"message": "Chat deleted successfully"}