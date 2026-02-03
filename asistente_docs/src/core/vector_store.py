# src/core/vector_store.py
"""
Opción B: 1 índice FAISS por documento dentro de cada chat.

Ruta:
    data/vector_dbs/chats/{chat_id}/docs/{doc_id}/index.faiss
    data/vector_dbs/chats/{chat_id}/docs/{doc_id}/metadata.json
"""

import json
import shutil
from pathlib import Path
from typing import Dict, List, Optional, Any

from langchain.schema import Document
from langchain_community.vectorstores import FAISS
from langchain_community.embeddings import HuggingFaceEmbeddings

from .config import settings


class VectorStoreManager:
    def __init__(self):
        self.embeddings = HuggingFaceEmbeddings(
            model_name=settings.EMBEDDING_MODEL,
            model_kwargs={"device": "cpu"},
            encode_kwargs={"normalize_embeddings": True},
        )
        settings.create_directories()

    def get_embeddings(self) -> HuggingFaceEmbeddings:
        return self.embeddings

    # -----------------------------
    # Paths (Opción B)
    # -----------------------------
    def _get_chat_root(self, chat_id: str) -> Path:
        return settings.VECTOR_DB_DIR / "chats" / chat_id

    def _get_doc_root(self, chat_id: str, doc_id: str) -> Path:
        # Soporte para carpeta global con ID especial "global"
        if chat_id == "global":
            return settings.VECTOR_DB_DIR / "global" / "docs" / doc_id
        return self._get_chat_root(chat_id) / "docs" / doc_id

    def _get_doc_metadata_path(self, chat_id: str, doc_id: str) -> Path:
        return self._get_doc_root(chat_id, doc_id) / "metadata.json"

    # -----------------------------
    # Create / Update per-doc store
    # -----------------------------
    def create_vector_store(
        self,
        session_id: str,  # en tu backend: session_id == chat_id
        doc_id: str,
        chunks: List[Document],
        filename: str,
    ) -> None:
        if not chunks:
            raise ValueError("Cannot create vector store with empty chunks list")

        doc_root = self._get_doc_root(session_id, doc_id)
        doc_root.mkdir(parents=True, exist_ok=True)

        # Asegurar metadata estable (clave para trazabilidad)
        for i, ch in enumerate(chunks):
            ch.metadata["chat_session_id"] = session_id
            ch.metadata["document_id"] = doc_id
            ch.metadata["filename"] = filename
            ch.metadata["source"] = filename  # mantiene trazabilidad consistente
            ch.metadata.setdefault("chunk_index", i)

        faiss_file = doc_root / "index.faiss"

        if faiss_file.exists():
            # reemplaza para evitar duplicados
            shutil.rmtree(doc_root, ignore_errors=True)
            doc_root.mkdir(parents=True, exist_ok=True)
            vs = FAISS.from_documents(chunks, self.embeddings)
        else:
            vs = FAISS.from_documents(chunks, self.embeddings)

        vs.save_local(str(doc_root))

        self._save_document_metadata(
            session_id=session_id,
            doc_id=doc_id,
            filename=filename,
            num_chunks=len(chunks),
        )

    def _save_document_metadata(
        self,
        session_id: str,
        doc_id: str,
        filename: str,
        num_chunks: int,
    ) -> None:
        from datetime import datetime

        meta = {
            "document_id": doc_id,
            "filename": filename,
            "num_chunks": num_chunks,
            "chat_session_id": session_id,
            "indexed_at": datetime.utcnow().isoformat(),
            "status": "indexed",
        }

        p = self._get_doc_metadata_path(session_id, doc_id)
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            json.dump(meta, f, indent=2, ensure_ascii=False)

    # -----------------------------
    # Read metadata
    # -----------------------------
    def get_document_metadata(self, session_id: str, doc_id: str) -> Optional[Dict[str, Any]]:
        p = self._get_doc_metadata_path(session_id, doc_id)
        if not p.exists():
            return None
        try:
            with open(p, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return None

    def document_exists(self, session_id: str, doc_id: str) -> bool:
        doc_root = self._get_doc_root(session_id, doc_id)
        return (doc_root / "index.faiss").exists()

    # -----------------------------
    # Load vectorstore (por doc)
    # -----------------------------
    def load_vectorstore(self, session_id: str, doc_id: str) -> FAISS:
        doc_root = self._get_doc_root(session_id, doc_id)
        faiss_file = doc_root / "index.faiss"
        if not faiss_file.exists():
            raise FileNotFoundError(f"No FAISS index for doc {doc_id} in chat {session_id}")
        return FAISS.load_local(
            str(doc_root),
            self.embeddings,
            allow_dangerous_deserialization=True,
        )

    # -----------------------------
    # Delete
    # -----------------------------
    def delete_vector_store(self, session_id: str, doc_id: Optional[str] = None) -> bool:
        if doc_id:
            doc_root = self._get_doc_root(session_id, doc_id)
            if doc_root.exists():
                shutil.rmtree(doc_root)
                return True
            return False

        chat_root = self._get_chat_root(session_id)
        if chat_root.exists():
            shutil.rmtree(chat_root)
            return True
        return False

    def merge_doc_into_chat_store(self, session_id: str, chat_id: str, doc_id: str) -> None:
        # No-op en Opción B
        pass
