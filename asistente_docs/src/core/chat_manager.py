# src/core/chat_manager.py
"""
Capa de servicio para gestión de chats.

Orquesta el acceso al repositorio de chats (Mongo o JSON)
y ofrece métodos de alto nivel usados por las rutas y servicios:

- Crear / listar / obtener / eliminar chats
- Registrar mensajes
- Asociar documentos a un chat
- Eliminar un documento de todos los chats
"""

from typing import Dict, Any, List, Optional
from datetime import datetime, timezone

from .chat_repository import ChatRepository
from .chat_repository_mongo import ChatRepositoryMongo
from .chat_repository_json import ChatRepositoryJSON
from .config import settings


class ChatManager:
    def __init__(self) -> None:
        """
        Si settings.CHAT_STORAGE == "json" usa almacenamiento local,
        en caso contrario usa MongoDB.
        """
        storage = getattr(settings, "CHAT_STORAGE", "mongo")
        if storage == "json":
            self.repo: ChatRepository = ChatRepositoryJSON()
        else:
            self.repo: ChatRepository = ChatRepositoryMongo()

    # --------------------------------------------------
    # Helper interno: ISO UTC con Z (evita desfase horario en frontend)
    # --------------------------------------------------
    def _now_iso_utc(self) -> str:
        """
        Devuelve timestamp ISO 8601 con timezone UTC explícito (Z).
        Ejemplo: 2026-01-24T04:09:00.123Z
        """
        return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

    # --------------------------------------------------
    # Helper interno: auto-nombres "Chat sin título – N"
    # --------------------------------------------------
    def _generate_untitled_title(self) -> str:
        """
        Genera un nombre del tipo:
        "Chat sin título – 1", "Chat sin título – 2", etc.
        a partir de los títulos existentes.
        """
        base = "Chat sin título"
        chats = self.list_chats()
        max_num = 0

        for ch in chats:
            title = (ch.get("title") or "").strip()
            if not title.startswith(base):
                continue

            # Extraer la parte numérica después de "Chat sin título"
            suffix = title[len(base):].lstrip(" -–")
            if not suffix:
                continue

            num_str = ""
            for c in suffix:
                if c.isdigit():
                    num_str += c
                else:
                    break

            if not num_str:
                continue

            try:
                n = int(num_str)
            except ValueError:
                continue

            if n > max_num:
                max_num = n

        return f"{base} – {max_num + 1}"

    # --------------------------------------------------
    # Chats básicos
    # --------------------------------------------------
    def create_chat(self, title: str = "Nuevo chat") -> str:
        """
        Crea un chat.

        - Si desde el frontend llaman con un título (ej. al usar "Nuevo chat"),
            se guarda ese título.
        - Si se crea sin título explícito y el usuario empieza a escribir,
            el nombre se autogenera en add_message (Ticket 7).
        """
        return self.repo.create_chat(title)

    def get_chat(self, chat_id: str) -> Optional[Dict[str, Any]]:
        return self.repo.get_chat(chat_id)

    def list_chats(self) -> List[Dict[str, Any]]:
        return self.repo.list_chats()

    def delete_chat(self, chat_id: str) -> bool:
        return self.repo.delete_chat(chat_id)

    def rename_chat(self, chat_id: str, title: str) -> None:
        """
        Renombrar explícitamente un chat (acción desde la UI).

        Se usa, por ejemplo, cuando el usuario edita el nombre
        en la lista de "CHATS REGISTRADOS".
        """
        clean = (title or "").strip()
        if not clean:
            return
        self.repo.update_chat_title(chat_id, clean)

    def activate_chat(self, chat_id: str) -> None:
        """Marca el chat como visible (sale de borrador)."""
        try:
            self.repo.activate_chat(chat_id)
        except Exception:
            # No queremos que esto rompa la UX si falla el repo.
            pass

    # --------------------------------------------------
    # Mensajes
    # --------------------------------------------------
    def add_message(self, chat_id: str, message: Dict[str, Any]) -> None:
        """
        Normaliza el mensaje (asegurando timestamp),
        lo guarda y, si es el primer mensaje de usuario en un chat
        sin nombre "real", genera un título (Ticket 7).

        Lógica de auto-título:
        - Si el chat tenía título por defecto ("Nuevo chat" o vacío)
            y este es el primer mensaje de usuario:
            - Si hay texto, se toma el snippet (hasta 60 chars).
            - Si no hay texto, se genera "Chat sin título – N".
        - Si el chat ya tenía un título manual, NO se lo pisa.
        """
        existing_chat = self.get_chat(chat_id)
        existing_messages = existing_chat.get("messages", []) if existing_chat else []

        msg = {
            "type": message.get("type"),
            "text": message.get("text", ""),
            # ✅ Antes: datetime.utcnow().isoformat() (naive, sin TZ) -> causaba desfase
            "ts": message.get("ts") or self._now_iso_utc(),
        }
        self.repo.add_message(chat_id, msg)

        # TÍTULO AUTOMÁTICO: primer mensaje de usuario
        if msg["type"] == "user" and len(existing_messages) == 0:
            # Título actualmente guardado
            current_title = (
                (existing_chat.get("title") or "").strip() if existing_chat else ""
            )

            # Solo auto-renombramos si aún está con título genérico
            if not current_title or current_title.lower() == "nuevo chat":
                raw = (msg["text"] or "").strip().replace("\n", " ")

                if raw:
                    # snippet del primer mensaje (tu lógica original)
                    title = raw[:60]
                else:
                    # si el mensaje está vacío, usar "Chat sin título – N"
                    title = self._generate_untitled_title()

                self.repo.update_chat_title(chat_id, title)

    # --------------------------------------------------
    # Documentos asociados
    # --------------------------------------------------
    def attach_document_to_chat(
        self,
        chat_id: str,
        doc_id: str,
        filename: str,
        chunks_created: int = 0,
    ) -> None:
        """
        Asocia un documento a un chat (guardando metadata básica).
        """
        doc_ref = {
            "id": doc_id,
            "filename": filename,
            "chunks": chunks_created,
            # ✅ Antes: datetime.utcnow().isoformat() (naive, sin TZ) -> desfase de hora/fecha
            "added_at": self._now_iso_utc(),
        }
        self.repo.add_document(chat_id, doc_ref)

    def get_documents_for_chat(self, chat_id: str) -> List[str]:
        return self.repo.get_documents_for_chat(chat_id)

    # --------------------------------------------------
    # Carpeta asociada al chat (servidor de PDFs)
    # --------------------------------------------------
    def set_chat_folder(self, chat_id: str, folder_id: str) -> bool:
        """
        Asocia un identificador de carpeta lógica (folder_id) al chat.
        Internamente se guarda en el campo 'folder_path' del documento del chat.
        """
        return self.repo.set_chat_folder(chat_id, folder_id)

    def get_chat_folder(self, chat_id: str) -> Optional[str]:
        """
        Devuelve el identificador de carpeta asociada al chat, si existe.
        """
        return self.repo.get_chat_folder(chat_id)

    # --------------------------------------------------
    # Eliminar documentos de todos los chats
    # --------------------------------------------------
    def remove_document_from_all_chats(self, doc_id: str) -> None:
        chats = self.list_chats()
        for chat in chats:
            cid = chat.get("id")
            if cid:
                self.repo.remove_document_from_chat(cid, doc_id)


# Singleton instance
chat_manager = ChatManager()