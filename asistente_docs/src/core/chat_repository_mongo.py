# src/core/chat_repository_mongo.py
"""
Repositorio de chats en MongoDB.
Se usa cuando settings.CHAT_STORAGE == "mongo".
"""

from typing import List, Dict, Optional, Any
from datetime import datetime
import uuid

from pymongo import MongoClient, ASCENDING, DESCENDING

from .config import settings
from .chat_repository import ChatRepository


class MongoChatRepository(ChatRepository):
    def __init__(self):
        self.client = MongoClient(settings.MONGO_URI)
        self.db = self.client[settings.MONGO_DB_NAME]
        self.col = self.db[settings.MONGO_CHAT_COLLECTION]
        try:
            self.col.create_index([("id", ASCENDING)], unique=True)
            self.col.create_index([("updated_at", DESCENDING)])
        except Exception:
            pass

    def _now(self) -> str:
        return datetime.now().isoformat()

    # ---------------- CRUD chats ----------------
    def create_chat(self, title: str = "Nuevo chat") -> str:
        chat_id = str(uuid.uuid4())
        now = self._now()
        doc = {
            "id": chat_id,
            "title": title,
            "created_at": now,
            "updated_at": now,
            "messages": [],
            "document_ids": [],
            "folder_path": None,
        }
        self.col.insert_one(doc)
        return chat_id

    def list_chats(self) -> List[Dict[str, Any]]:
        return list(self.col.find({}, {"_id": 0}).sort("updated_at", -1))

    def get_chat(self, chat_id: str) -> Optional[Dict[str, Any]]:
        return self.col.find_one({"id": chat_id}, {"_id": 0})

    def delete_chat(self, chat_id: str) -> bool:
        res = self.col.delete_one({"id": chat_id})
        return res.deleted_count > 0

    # ---------------- Messages ----------------
    def add_message(self, chat_id: str, msg: Dict[str, Any]) -> None:
        self.col.update_one(
            {"id": chat_id},
            {
                "$push": {
                    "messages": {
                        "type": msg.get("type"),
                        "text": msg.get("text", ""),
                        "ts": msg.get("ts") or self._now(),
                    }
                },
                "$set": {"updated_at": self._now()},
            },
        )

    # ---------------- Documents ----------------
    def add_document_to_chat(self, chat_id: str, doc_id: str) -> None:
        self.col.update_one(
            {"id": chat_id},
            {"$addToSet": {"document_ids": doc_id}, "$set": {"updated_at": self._now()}},
        )

    def get_documents_for_chat(self, chat_id: str) -> List[str]:
        chat = self.get_chat(chat_id)
        return chat.get("document_ids", []) if chat else []

    def remove_document_from_chat(self, chat_id: str, doc_id: str) -> bool:
        res = self.col.update_one(
            {"id": chat_id},
            {"$pull": {"document_ids": doc_id}, "$set": {"updated_at": self._now()}},
        )
        return res.modified_count > 0

    # ---------------- Folder connection (fase futura) ----------------
    def set_chat_folder(self, chat_id: str, folder_path: str) -> bool:
        res = self.col.update_one(
            {"id": chat_id},
            {"$set": {"folder_path": folder_path, "updated_at": self._now()}},
        )
        return res.modified_count > 0

    def get_chat_folder(self, chat_id: str) -> Optional[str]:
        chat = self.get_chat(chat_id)
        return chat.get("folder_path") if chat else None