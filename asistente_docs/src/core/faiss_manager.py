# src/core/faiss_manager.py
import os
from pathlib import Path
from typing import Optional

import faiss

from .config import settings


class FaissManager:
    """
    Maneja FAISS por chat.
    - Cada doc tiene su index propio
    - Cada chat tiene un index combinado cacheado
    """

    def __init__(self):
        self.base_dir = Path(settings.DATA_DIR) / "faiss"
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

    # ======================================================
    # MERGE INCREMENTAL
    # ======================================================
    def merge_doc_into_chat(self, chat_id: str, doc_index_path: str):
        """
        Agrega un doc nuevo al FAISS del chat sin reconstruir todo.
        """
        doc_index = faiss.read_index(doc_index_path)

        chat_index = self.load_chat_index(chat_id)

        if chat_index is None:
            # primer doc del chat
            self.save_chat_index(chat_id, doc_index)
            return

        # merge
        faiss.merge_into(chat_index, doc_index, shift_ids=True)
        self.save_chat_index(chat_id, chat_index)