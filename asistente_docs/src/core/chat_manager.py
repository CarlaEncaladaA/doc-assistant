# src/core/chat_manager.py
from typing import List, Dict, Optional, Any

from .config import settings
from .chat_repository_json import LocalJsonChatRepository
from .chat_repository_mongo import MongoChatRepository


class ChatManager:
    """
    Fachada compatible con el frontend:
    - Internamente usa JSON o Mongo según settings.CHAT_STORAGE
    """

    def __init__(self):
        if settings.CHAT_STORAGE == "mongo":
            self.repo = MongoChatRepository()
        else:
            self.repo = LocalJsonChatRepository()

    def create_chat(self, title: str = "Nuevo chat") -> str:
        return self.repo.create_chat(title)

    def list_chats(self) -> List[Dict[str, Any]]:
        return self.repo.list_chats()

    def get_chat(self, chat_id: str) -> Optional[Dict[str, Any]]:
        return self.repo.get_chat(chat_id)

    def delete_chat(self, chat_id: str) -> bool:
        return self.repo.delete_chat(chat_id)

    def add_message(self, chat_id: str, msg: Dict[str, Any]) -> None:
        return self.repo.add_message(chat_id, msg)

    def add_document_to_chat(self, chat_id: str, doc_id: str) -> None:
        return self.repo.add_document_to_chat(chat_id, doc_id)

    def get_documents_for_chat(self, chat_id: str) -> List[str]:
        return self.repo.get_documents_for_chat(chat_id)

    def remove_document_from_chat(self, chat_id: str, doc_id: str) -> bool:
        return self.repo.remove_document_from_chat(chat_id, doc_id)

    # ----------------------------------------------------------
    # FASE FUTURA: Carpeta conectada por chat (RF6)
    # ----------------------------------------------------------
    def set_chat_folder(self, chat_id: str, folder_path: str) -> bool:
        fn = getattr(self.repo, "set_chat_folder", None)
        if callable(fn):
            return fn(chat_id, folder_path)
        return False

    def get_chat_folder(self, chat_id: str) -> Optional[str]:
        fn = getattr(self.repo, "get_chat_folder", None)
        if callable(fn):
            return fn(chat_id)
        return None