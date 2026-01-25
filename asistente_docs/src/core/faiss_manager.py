# src/core/faiss_manager.py
from pathlib import Path
from typing import Optional
import faiss

from .config import settings


class FaissManager:
    """
    Maneja FAISS por chat.
    Compatible con tu backend original + mejoras nuevas.
    """

    def __init__(self):
        self.base_dir = Path(settings.FAISS_DIR)
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def chat_index_path(self, chat_id: str) -> Path:
        return self.base_dir / f"chat_{chat_id}.faiss"

    def load_chat_index(self, chat_id: str) -> Optional[faiss.Index]:
        path = self.chat_index_path(chat_id)
        if not path.exists():
            return None
        return faiss.read_index(str(path))

    def save_chat_index(self, chat_id: str, index: faiss.Index):
        faiss.write_index(index, str(self.chat_index_path(chat_id)))

    def merge_doc_into_chat(self, chat_id: str, doc_index_path: str):
        """
        Incremental merge del FAISS de un documento dentro del FAISS del chat.
        """
        doc_index = faiss.read_index(doc_index_path)
        current = self.load_chat_index(chat_id)

        if current is None:
            self.save_chat_index(chat_id, doc_index)
            return

        faiss.merge_into(current, doc_index, shift_ids=True)
        self.save_chat_index(chat_id, current)

    def delete_chat_index(self, chat_id: str):
        """
        Elimina el índice FAISS asociado a un chat.
        """
        path = self.chat_index_path(chat_id)
        if path.exists():
            path.unlink()