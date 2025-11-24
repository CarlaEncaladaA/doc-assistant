# src/core/chat_repository.py
from typing import List, Dict, Optional, Any


class ChatRepository:
    def create_chat(self, title: str = "Nuevo chat") -> str:
        raise NotImplementedError

    def list_chats(self) -> List[Dict[str, Any]]:
        raise NotImplementedError

    def get_chat(self, chat_id: str) -> Optional[Dict[str, Any]]:
        raise NotImplementedError

    def delete_chat(self, chat_id: str) -> bool:
        raise NotImplementedError

    def add_message(self, chat_id: str, msg: Dict[str, Any]) -> None:
        raise NotImplementedError

    def add_document_to_chat(self, chat_id: str, doc_id: str) -> None:
        raise NotImplementedError

    def get_documents_for_chat(self, chat_id: str) -> List[str]:
        raise NotImplementedError

    def remove_document_from_chat(self, chat_id: str, doc_id: str) -> bool:
        raise NotImplementedError