# src/core/chat_repository.py
"""
Abstracción de repositorio de chats.

Se define una interfaz mínima que permite:
- Crear, listar, obtener y eliminar chats
- Registrar mensajes dentro de un chat
- Asociar documentos a un chat
- Quitar documentos de un chat
- (Opcional) asociar una carpeta física a un chat
"""

from typing import List, Dict, Optional, Any


class ChatRepository:
    """Interfaz base para persistencia de chats."""

    # ---------------- CRUD de chats ----------------
    def create_chat(self, title: str = "Nuevo chat") -> str:
        """Crea un chat y devuelve su ID."""
        raise NotImplementedError

    def list_chats(self) -> List[Dict[str, Any]]:
        """Lista todos los chats, ordenados típicamente por updated_at desc."""
        raise NotImplementedError

    def get_chat(self, chat_id: str) -> Optional[Dict[str, Any]]:
        """Devuelve un chat completo o None si no existe."""
        raise NotImplementedError

    def delete_chat(self, chat_id: str) -> bool:
        """Elimina un chat. Devuelve True si realmente se borró."""
        raise NotImplementedError

    def update_chat_title(self, chat_id: str, title: str) -> None:
        """Actualiza el título del chat."""
        raise NotImplementedError

    # ---------------- Visibilidad (borrador vs visible) ----------------
    def activate_chat(self, chat_id: str) -> None:
        """
        Marca el chat como "visible" (deja de ser borrador).

        Requisito de UX:
        - Al refrescar, el frontend crea un chat vacío.
        - Ese chat NO debe aparecer en el historial hasta que el usuario
          interactúe por primera vez: primer mensaje o primera carga de PDF.

        Esta llamada debe:
        - setear is_draft = False
        - actualizar updated_at / last_used_at
        """
        raise NotImplementedError

    # ---------------- Mensajes ----------------
    def add_message(self, chat_id: str, msg: Dict[str, Any]) -> None:
        """
        Agrega un mensaje al chat.
        Espera como mínimo:
        {
            "type": "user" | "ai" | "system" | "error",
            "text": "contenido",
            "ts": "iso8601"  # si no viene, el repo puede generarlo
        }
        """
        raise NotImplementedError

    # ---------------- Documentos ----------------
    def add_document(self, chat_id: str, doc: Dict[str, Any]) -> None:
        """
        Asocia un documento al chat. Se recomienda el formato:
        {
            "id": "<doc_id>",
            "filename": "archivo.pdf",
            "chunks": 123,
            "added_at": "iso8601"
        }
        """
        raise NotImplementedError

    def add_document_to_chat(self, chat_id: str, doc_id: str) -> None:
        """
        Alias más simple para almacenar solo el ID del documento
        (para compatibilidad hacia atrás).
        """
        raise NotImplementedError

    def get_documents_for_chat(self, chat_id: str) -> List[str]:
        """Devuelve los IDs de documentos asociados al chat."""
        raise NotImplementedError

    def remove_document_from_chat(self, chat_id: str, doc_id: str) -> bool:
        """Elimina la asociación de un documento con el chat."""
        raise NotImplementedError

    # ---------------- Carpeta asociada (fase futura) ----------------
    def set_chat_folder(self, chat_id: str, folder_path: str) -> bool:
        """Guarda la ruta de una carpeta asociada al chat."""
        raise NotImplementedError

    def get_chat_folder(self, chat_id: str) -> Optional[str]:
        """Recupera la ruta de carpeta asociada al chat, si existe."""
        raise NotImplementedError