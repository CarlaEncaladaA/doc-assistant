# src/core/chat_repository_mongo.py
"""
Repositorio de chats en MongoDB.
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
            {"type": "...", "text": "...", "ts": "iso8601"}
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
            # Nuevo índice para ordenar por último uso
            self.col.create_index([("last_used_at", DESCENDING)])
            # Para filtrar borradores rápidamente
            self.col.create_index([("is_draft", ASCENDING)])
            # ✅ TTL: eliminar borradores abandonados automáticamente.
            # Nota: TTL requiere un campo tipo Date (datetime), no string.
            self.col.create_index(
                [("draft_expires_at", ASCENDING)],
                expireAfterSeconds=0,
            )
        except Exception:
            pass

    # ------------------------------------------------------
    # Utilidades internas
    # ------------------------------------------------------
    def _now(self) -> str:
        return datetime.utcnow().isoformat()

    # ------------------------------------------------------
    # CRUD de chats
    # ------------------------------------------------------
    def create_chat(self, title: str = "Nuevo chat") -> str:
        chat_id = str(uuid.uuid4())
        now = self._now()
        # ✅ TTL de 24h para borradores que nunca se usan
        expires_at = datetime.utcnow() + timedelta(hours=24)
        doc = {
            "id": chat_id,
            "title": title,
            "created_at": now,
            "updated_at": now,
            # Nuevo campo: último uso (inicia igual que created_at/updated_at)
            "last_used_at": now,
            # NUEVO: por defecto los chats recién creados son borradores
            # (no aparecen en el historial hasta la primera interacción)
            "is_draft": True,
            # ✅ Campo Date para TTL
            "draft_expires_at": expires_at,
            "messages": [],
            "documents": [],
            "document_ids": [],
            "folder_path": None,
        }
        self.col.insert_one(doc)

        # ✅ FIX: hazlo visible inmediatamente en el historial
        # (esto además hace $unset de draft_expires_at dentro de activate_chat)
        self.activate_chat(chat_id)

        return chat_id

    def list_chats(self) -> List[Dict[str, Any]]:
        # ✅ UX: NO listar chats borradores (is_draft=True)
        # Si el campo no existe (chats antiguos), se consideran visibles.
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
                # ✅ Si el chat ya tuvo interacción, no debe borrarse por TTL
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
                    # Renombrar también cuenta como "uso" del chat
                    "last_used_at": now,
                    "is_draft": False,
                }
                ,
                # ✅ Si ya tuvo interacción, no debe borrarse por TTL
                "$unset": {"draft_expires_at": ""},
            },
        )

    # ------------------------------------------------------
    # Mensajes
    # ------------------------------------------------------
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
                    "last_used_at": now,  # enviar mensaje actualiza último uso
                    "is_draft": False,     # cualquier mensaje hace visible el chat
                },
                # ✅ Si ya tuvo interacción, no debe borrarse por TTL
                "$unset": {"draft_expires_at": ""},
            },
        )
        print(f"MongoDB update result: matched={result.matched_count}, modified={result.modified_count}")
        if result.matched_count == 0:
            print(f"Warning: No document found with id {chat_id}")
        elif result.modified_count == 0:
            print(f"Warning: Document found but not modified for id {chat_id}")

    def update_last_message(self, chat_id: str, ai_text: str) -> None:
        print(f"ChatRepositoryMongo.update_last_message called for chat {chat_id}")
        now = self._now()
        doc = self.col.find_one({"id": chat_id}, {"messages": 1})
        if doc and "messages" in doc and len(doc["messages"]) > 0:
            last_index = len(doc["messages"]) - 1
            result = self.col.update_one(
                {"id": chat_id},
                {
                    "$set": {
                        f"messages.{last_index}.ai_text": ai_text,
                        f"messages.{last_index}.ai_ts": now,
                        "updated_at": now,
                        "last_used_at": now,
                    }
                }
            )
            print(f"MongoDB update result: matched={result.matched_count}, modified={result.modified_count}")
            if result.matched_count == 0:
                print(f"Warning: No document found with id {chat_id}")
            elif result.modified_count == 0:
                print(f"Warning: Document found but not modified for id {chat_id}")
        else:
            print(f"Warning: No messages found for chat {chat_id}")

    # ------------------------------------------------------
    # Documentos
    # ------------------------------------------------------
    def add_document(self, chat_id: str, doc: Dict[str, Any]) -> None:
        doc_id = doc.get("id")
        now = self._now()
        update: Dict[str, Any] = {
            "$set": {
                "updated_at": now,
                "last_used_at": now,  # asociar documento también cuenta como uso
                "is_draft": False,     # subir/adjuntar documento hace visible el chat
            },
            # ✅ Si ya tuvo interacción, no debe borrarse por TTL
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
                # ✅ Si ya tuvo interacción, no debe borrarse por TTL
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
                # ✅ Si ya tuvo interacción, no debe borrarse por TTL
                "$unset": {"draft_expires_at": ""},
            },
        )
        return res.modified_count > 0

    # ------------------------------------------------------
    # Carpeta asociada (fase futura)
    # ------------------------------------------------------
    def set_chat_folder(self, chat_id: str, folder_path: str) -> bool:
        now = self._now()
        res = self.col.update_one(
            {"id": chat_id},
            {
                "$set": {
                    "folder_path": folder_path,
                    "updated_at": now,
                    "last_used_at": now,
                    "is_draft": False,  # conectar carpeta hace visible el chat
                },
                # ✅ Si ya tuvo interacción, no debe borrarse por TTL
                "$unset": {"draft_expires_at": ""},
            },
        )
        return res.modified_count > 0

    def get_chat_folder(self, chat_id: str) -> Optional[str]:
        chat = self.get_chat(chat_id)
        return chat.get("folder_path") if chat else None