# src/core/chat_manager.py
from typing import Dict, Any, List, Optional
from uuid import uuid4
from datetime import datetime

from .chat_repository import ChatRepository
from .chat_repository_mongo import ChatRepositoryMongo
from .chat_repository_json import ChatRepositoryJSON
from . import settings


class ChatManager:
    def __init__(self):
        # usa mongo por defecto; si config dice JSON, usa JSON
        if getattr(settings, "CHAT_STORAGE", "mongo") == "json":
            self.repo: ChatRepository = ChatRepositoryJSON()
        else:
            self.repo: ChatRepository = ChatRepositoryMongo()

    # ---------------------------
    # Chats básicos
    # ---------------------------
    def create_chat(self) -> str:
        chat_id = str(uuid4())
        self.repo.create_chat({
            "id": chat_id,
            "title": "Nuevo chat",
            "messages": [],
            "documents": [],
            "created_at": datetime.utcnow().isoformat(),
            "updated_at": datetime.utcnow().isoformat()
        })
        return chat_id

    def get_chat(self, chat_id: str) -> Optional[Dict[str, Any]]:
        return self.repo.get_chat(chat_id)

    def list_chats(self) -> List[Dict[str, Any]]:
        return self.repo.list_chats()

    def delete_chat(self, chat_id: str) -> bool:
        return self.repo.delete_chat(chat_id)

    def add_message(self, chat_id: str, message: Dict[str, Any]) -> None:
        self.repo.add_message(chat_id, message)

    # ---------------------------
    # ✅ Documentos asociados
    # ---------------------------
    def attach_document_to_chat(
        self,
        chat_id: str,
        doc_id: str,
        filename: str,
        chunks_created: int = 0
    ) -> None:
        """
        Guarda el doc dentro del chat:
        documents: [{id, filename, chunks, added_at}]
        """
        doc_ref = {
            "id": doc_id,
            "filename": filename,
            "chunks": chunks_created,
            "added_at": datetime.utcnow().isoformat()
        }
        self.repo.add_document(chat_id, doc_ref)

    def get_documents_for_chat(self, chat_id: str) -> List[str]:
        chat = self.get_chat(chat_id)
        if not chat:
            return []
        docs = chat.get("documents", [])
        ids = []
        for d in docs:
            if isinstance(d, dict) and "id" in d:
                ids.append(d["id"])
            elif isinstance(d, str):
                ids.append(d)
        return ids

    def remove_document_from_all_chats(self, doc_id: str) -> None:
        """
        Cuando se elimina un doc globalmente.
        """
        chats = self.list_chats()
        for c in chats:
            cid = c.get("id")
            if cid:
                self.repo.remove_document(cid, doc_id)