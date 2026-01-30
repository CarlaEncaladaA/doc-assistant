#src/core/chat_repository_mongo.py

"""
Repositorio de chats en MongoDB.

✅ FIXED BUGS:
- Bug #1: Ahora guarda y recupera 'sources' junto con ai_text
"""

from __future__ import annotations

from typing import List, Dict, Optional, Any
from datetime import datetime, timedelta
import uuid

from pymongo import MongoClient, ASCENDING, DESCENDING

from .config import settings


class ChatRepositoryMongo:
    """
    Implementación del repositorio de chats usando MongoDB.

    Estructura de documento:

    {
        "id": "<chat_id>",
        "title": "Nuevo chat",
        "created_at": "iso8601",
        "updated_at": "iso8601",
        "last_used_at": "iso8601",
        "messages": [
            {
                "type": "...", 
                "text": "...", 
                "ts": "iso8601",
                "ai_text": "...",  # respuesta del AI
                "ai_ts": "iso8601",
                "sources": ["file1.pdf", "file2.pdf"]  # ✅ NUEVO
            }
        ],
        "documents": [
            {"id": "<doc_id>", "filename": "archivo.pdf", "chunks": 123, "added_at": "iso8601"}
        ],
        "document_ids": ["<doc_id1>", "<doc_id2>", ...],
        "folder_path": "/ruta/opcional"
    }
    """

    def __init__(self) -> None:
        self.client = MongoClient(settings.MONGO_URI)
        self.db = self.client[settings.MONGO_DB_NAME]
        self.col = self.db[settings.MONGO_CHAT_COLLECTION]

        try:
            self.col.create_index([("id", ASCENDING)], unique=True)
            self.col.create_index([("updated_at", DESCENDING)])
            self.col.create_index([("last_used_at", DESCENDING)])
            self.col.create_index([("is_draft", ASCENDING)])
            self.col.create_index(
                [("draft_expires_at", ASCENDING)],
                expireAfterSeconds=0,
            )
        except Exception:
            pass

    def _now(self) -> str:
        return datetime.utcnow().isoformat()

    def create_chat(self, title: str = "Nuevo chat") -> str:
        chat_id = str(uuid.uuid4())
        now = self._now()
        expires_at = datetime.utcnow() + timedelta(hours=24)
        doc = {
            "id": chat_id,
            "title": title,
            "created_at": now,
            "updated_at": now,
            "last_used_at": now,
            "is_draft": True,
            "draft_expires_at": expires_at,
            "messages": [],
            "documents": [],
            "document_ids": [],
            "folder_path": None,
        }
        self.col.insert_one(doc)
        self.activate_chat(chat_id)
        return chat_id

    def list_chats(self) -> List[Dict[str, Any]]:
        return list(
            self.col.find({"is_draft": {"$ne": True}}, {"_id": 0}).sort(
                [("last_used_at", DESCENDING), ("updated_at", DESCENDING)]
            )
        )

    def activate_chat(self, chat_id: str) -> None:
        """Marca un chat como visible (sale de borrador) y desactiva TTL."""
        now = self._now()
        self.col.update_one(
            {"id": chat_id},
            {
                "$set": {
                    "is_draft": False,
                    "updated_at": now,
                    "last_used_at": now,
                },
                "$unset": {"draft_expires_at": ""},
            },
        )

    def get_chat(self, chat_id: str) -> Optional[Dict[str, Any]]:
        return self.col.find_one({"id": chat_id}, {"_id": 0})

    def delete_chat(self, chat_id: str) -> bool:
        res = self.col.delete_one({"id": chat_id})
        return res.deleted_count > 0

    def update_chat_title(self, chat_id: str, title: str) -> None:
        now = self._now()
        self.col.update_one(
            {"id": chat_id},
            {
                "$set": {
                    "title": title,
                    "updated_at": now,
                    "last_used_at": now,
                    "is_draft": False,
                },
                "$unset": {"draft_expires_at": ""},
            },
        )

    def add_message(self, chat_id: str, msg: Dict[str, Any]) -> None:
        print(f"ChatRepositoryMongo.add_message called for chat {chat_id}")
        now = self._now()
        ts = msg.get("ts") or now
        print(f"Updating MongoDB document with id: {chat_id}")
        result = self.col.update_one(
            {"id": chat_id},
            {
                "$push": {
                    "messages": {
                        "type": msg.get("type"),
                        "text": msg.get("text", ""),
                        "ts": ts,
                    }
                },
                "$set": {
                    "updated_at": now,
                    "last_used_at": now,
                    "is_draft": False,
                },
                "$unset": {"draft_expires_at": ""},
            },
        )
        print(f"MongoDB update result: matched={result.matched_count}, modified={result.modified_count}")
        if result.matched_count == 0:
            print(f"Warning: No document found with id {chat_id}")
        elif result.modified_count == 0:
            print(f"Warning: Document found but not modified for id {chat_id}")

    def update_last_message(self, chat_id: str, ai_text: str, sources: List[str] = None) -> None:
        """
        ✅ FIX Bug #1: Ahora acepta y guarda 'sources' junto con ai_text
        """
        print(f"ChatRepositoryMongo.update_last_message called for chat {chat_id}")
        now = self._now()
        doc = self.col.find_one({"id": chat_id}, {"messages": 1})
        if doc and "messages" in doc and len(doc["messages"]) > 0:
            last_index = len(doc["messages"]) - 1
            
            # ✅ FIX Bug #1: Guardar sources si existen
            update_fields = {
                f"messages.{last_index}.ai_text": ai_text,
                f"messages.{last_index}.ai_ts": now,
                "updated_at": now,
                "last_used_at": now,
            }
            
            if sources and isinstance(sources, list):
                update_fields[f"messages.{last_index}.sources"] = sources
            
            result = self.col.update_one(
                {"id": chat_id},
                {"$set": update_fields}
            )
            print(f"MongoDB update result: matched={result.matched_count}, modified={result.modified_count}")
            if result.matched_count == 0:
                print(f"Warning: No document found with id {chat_id}")
            elif result.modified_count == 0:
                print(f"Warning: Document found but not modified for id {chat_id}")
        else:
            print(f"Warning: No messages found for chat {chat_id}")

    def add_document(self, chat_id: str, doc: Dict[str, Any]) -> None:
        doc_id = doc.get("id")
        now = self._now()
        update: Dict[str, Any] = {
            "$set": {
                "updated_at": now,
                "last_used_at": now,
                "is_draft": False,
            },
            "$unset": {"draft_expires_at": ""},
        }

        if doc_id:
            update.setdefault("$addToSet", {})
            update["$addToSet"]["document_ids"] = doc_id

        update.setdefault("$push", {})
        update["$push"]["documents"] = doc

        self.col.update_one({"id": chat_id}, update)

    def add_document_to_chat(self, chat_id: str, doc_id: str) -> None:
        now = self._now()
        self.col.update_one(
            {"id": chat_id},
            {
                "$addToSet": {"document_ids": doc_id},
                "$set": {
                    "updated_at": now,
                    "last_used_at": now,
                    "is_draft": False,
                },
                "$unset": {"draft_expires_at": ""},
            },
        )

    def get_documents_for_chat(self, chat_id: str) -> List[str]:
        chat = self.get_chat(chat_id)
        if not chat:
            return []

        ids = list(chat.get("document_ids", []))

        for d in chat.get("documents", []):
            if isinstance(d, dict):
                did = d.get("id")
                if did and did not in ids:
                    ids.append(did)

        return ids

    def remove_document_from_chat(self, chat_id: str, doc_id: str) -> bool:
        now = self._now()
        res = self.col.update_one(
            {"id": chat_id},
            {
                "$pull": {
                    "document_ids": doc_id,
                    "documents": {"id": doc_id},
                },
                "$set": {
                    "updated_at": now,
                    "last_used_at": now,
                },
                "$unset": {"draft_expires_at": ""},
            },
        )
        return res.modified_count > 0

    def set_chat_folder(self, chat_id: str, folder_path: str) -> bool:
        now = self._now()
        res = self.col.update_one(
            {"id": chat_id},
            {
                "$set": {
                    "folder_path": folder_path,
                    "updated_at": now,
                    "last_used_at": now,
                    "is_draft": False,
                },
                "$unset": {"draft_expires_at": ""},
            },
        )
        return res.modified_count > 0

    def get_chat_folder(self, chat_id: str) -> Optional[str]:
        chat = self.get_chat(chat_id)
        return chat.get("folder_path") if chat else None