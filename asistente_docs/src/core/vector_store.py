"""Vector store management for document embeddings (per-session FAISS)."""
from __future__ import annotations

import pickle
import shutil
from pathlib import Path
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta

from langchain_community.vectorstores import FAISS
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain.schema import Document

from .config import settings


class VectorStoreManager:
    """Manages FAISS vector stores, per session, with simple caches."""

    def __init__(self):
        self.embeddings = None
        self._metadata_cache: Dict[str, Dict[str, Dict]] = {}
        self._chat_vector_cache: Dict[str, Dict[str, FAISS]] = {}

    # ----------------------------------------------------------
    # Paths
    # ----------------------------------------------------------
    def _session_root(self, session_id: str) -> Path:
        return settings.FAISS_ROOT / session_id

    def _get_vector_db_path(self, session_id: str, doc_id: str) -> Path:
        return self._session_root(session_id) / "docs" / doc_id

    def _get_chat_vector_db_path(self, session_id: str, chat_id: str) -> Path:
        return self._session_root(session_id) / "chats" / chat_id

    def _get_folder_vector_db_path(self, session_id: str, folder_id: str) -> Path:
        return self._session_root(session_id) / "folders" / folder_id

    def _get_metadata_path(self, session_id: str) -> Path:
        return settings.CACHE_DIR / f"metadata_{session_id}.pkl"

    # ----------------------------------------------------------
    def get_embeddings(self) -> HuggingFaceEmbeddings:
        if self.embeddings is None:
            self.embeddings = HuggingFaceEmbeddings(
                model_name=settings.EMBEDDING_MODEL,
                model_kwargs={"device": "cpu"},
                encode_kwargs={"normalize_embeddings": True},
            )
        return self.embeddings

    # ----------------------------------------------------------
    # Metadata helpers (per session)
    # ----------------------------------------------------------
    def _load_metadata(self, session_id: str) -> Dict[str, Dict]:
        if session_id in self._metadata_cache:
            return self._metadata_cache[session_id]

        metadata_path = self._get_metadata_path(session_id)
        cache: Dict[str, Dict] = {}
        if metadata_path.exists():
            try:
                with open(metadata_path, "rb") as f:
                    cache = pickle.load(f)
            except Exception:
                cache = {}
        self._metadata_cache[session_id] = cache
        return cache

    def _save_metadata(self, session_id: str) -> None:
        metadata_path = self._get_metadata_path(session_id)
        metadata_path.parent.mkdir(parents=True, exist_ok=True)
        with open(metadata_path, "wb") as f:
            pickle.dump(self._metadata_cache.get(session_id, {}), f)

    # ----------------------------------------------------------
    # FAISS por documento
    # ----------------------------------------------------------
    def document_exists(self, session_id: str, doc_id: str) -> bool:
        return self._get_vector_db_path(session_id, doc_id).exists()

    def create_vector_store(
        self,
        session_id: str,
        doc_id: str,
        documents: List[Document],
        filename: str,
    ) -> FAISS:
        embeddings = self.get_embeddings()
        vector_store = FAISS.from_documents(documents, embeddings)

        vector_db_path = self._get_vector_db_path(session_id, doc_id)
        vector_db_path.mkdir(parents=True, exist_ok=True)
        vector_store.save_local(str(vector_db_path))

        metadata_cache = self._load_metadata(session_id)
        metadata_cache[doc_id] = {
            "filename": filename,
            "created_at": datetime.now().isoformat(),
            "num_chunks": len(documents),
            "total_chars": sum(len(doc.page_content) for doc in documents),
        }
        self._save_metadata(session_id)
        return vector_store

    def load_vector_store(self, session_id: str, doc_id: str) -> Optional[FAISS]:
        vector_db_path = self._get_vector_db_path(session_id, doc_id)
        if not vector_db_path.exists():
            return None

        try:
            embeddings = self.get_embeddings()
            return FAISS.load_local(
                str(vector_db_path),
                embeddings,
                allow_dangerous_deserialization=True,
            )
        except Exception:
            return None

    # ----------------------------------------------------------
    # FAISS combinado
    # ----------------------------------------------------------
    def get_combined_vector_store(self, session_id: str, doc_ids: List[str]) -> Optional[FAISS]:
        if not doc_ids:
            return None

        base: Optional[FAISS] = None
        for doc_id in doc_ids:
            store = self.load_vector_store(session_id, doc_id)
            if store is None:
                continue
            if base is None:
                base = store
            else:
                base.merge_from(store)
        return base

    # ----------------------------------------------------------
    # FAISS por chat (persistente)
    # ----------------------------------------------------------
    def get_or_create_chat_vector_store(self, session_id: str, chat_id: str, doc_ids: List[str]) -> Optional[FAISS]:
        session_cache = self._chat_vector_cache.setdefault(session_id, {})
        if chat_id in session_cache:
            return session_cache[chat_id]

        chat_path = self._get_chat_vector_db_path(session_id, chat_id)

        if chat_path.exists():
            try:
                embeddings = self.get_embeddings()
                store = FAISS.load_local(
                    str(chat_path),
                    embeddings,
                    allow_dangerous_deserialization=True,
                )
                session_cache[chat_id] = store
                return store
            except Exception:
                pass

        combined = self.get_combined_vector_store(session_id, doc_ids)
        if combined is None:
            return None

        chat_path.mkdir(parents=True, exist_ok=True)
        combined.save_local(str(chat_path))
        session_cache[chat_id] = combined
        return combined

    def merge_doc_into_chat_store(self, session_id: str, chat_id: str, doc_id: str) -> Optional[FAISS]:
        self._chat_vector_cache.get(session_id, {}).pop(chat_id, None)

        doc_store = self.load_vector_store(session_id, doc_id)
        if doc_store is None:
            return None

        chat_path = self._get_chat_vector_db_path(session_id, chat_id)
        embeddings = self.get_embeddings()

        if chat_path.exists():
            try:
                chat_store = FAISS.load_local(
                    str(chat_path),
                    embeddings,
                    allow_dangerous_deserialization=True,
                )
                chat_store.merge_from(doc_store)
                chat_store.save_local(str(chat_path))
                self._chat_vector_cache.setdefault(session_id, {})[chat_id] = chat_store
                return chat_store
            except Exception:
                pass

        chat_path.mkdir(parents=True, exist_ok=True)
        doc_store.save_local(str(chat_path))
        self._chat_vector_cache.setdefault(session_id, {})[chat_id] = doc_store
        return doc_store

    # ----------------------------------------------------------
    # Delete / cleanup
    # ----------------------------------------------------------
    def delete_vector_store(self, session_id: str, doc_id: str) -> bool:
        try:
            path = self._get_vector_db_path(session_id, doc_id)
            if path.exists():
                shutil.rmtree(path)
            self._metadata_cache.setdefault(session_id, {}).pop(doc_id, None)
            self._save_metadata(session_id)
            return True
        except Exception:
            return False

    def delete_session_vector_store(self, session_id: str) -> bool:
        root = self._session_root(session_id)
        removed = False
        if root.exists():
            shutil.rmtree(root, ignore_errors=True)
            removed = True
        metadata_path = self._get_metadata_path(session_id)
        if metadata_path.exists():
            metadata_path.unlink()
            removed = True
        self._metadata_cache.pop(session_id, None)
        self._chat_vector_cache.pop(session_id, None)
        return removed

    def cleanup_old_sessions(self, max_age_hours: int) -> int:
        now = datetime.now()
        deleted = 0
        for session_dir in settings.FAISS_ROOT.glob("*"):
            if not session_dir.is_dir():
                continue
            mtime = datetime.fromtimestamp(session_dir.stat().st_mtime)
            if now - mtime > timedelta(hours=max_age_hours):
                shutil.rmtree(session_dir, ignore_errors=True)
                metadata_path = self._get_metadata_path(session_dir.name)
                if metadata_path.exists():
                    metadata_path.unlink()
                deleted += 1
        return deleted

    # ----------------------------------------------------------
    # List / metadata
    # ----------------------------------------------------------
    def list_documents(self, session_id: str) -> List[Dict]:
        metadata_cache = self._load_metadata(session_id)
        result = []
        for doc_id, metadata in metadata_cache.items():
            result.append(
                {
                    "id": doc_id,
                    "filename": metadata.get("filename"),
                    "created_at": metadata.get("created_at"),
                    "num_chunks": metadata.get("num_chunks"),
                    "total_chars": metadata.get("total_chars"),
                    "exists": self.document_exists(session_id, doc_id),
                }
            )
        return sorted(result, key=lambda x: x.get("created_at", ""), reverse=True)

    def get_document_metadata(self, session_id: str, doc_id: str) -> Optional[Dict[str, Any]]:
        metadata_cache = self._load_metadata(session_id)
        return metadata_cache.get(doc_id)

    # ----------------------------------------------------------
    # Índice a nivel de carpeta
    # ----------------------------------------------------------
    def create_folder_doc_index(self, session_id: str, folder_id: str, docs: List[Document]) -> FAISS:
        embeddings = self.get_embeddings()
        vector_store = FAISS.from_documents(docs, embeddings)

        folder_path = self._get_folder_vector_db_path(session_id, folder_id)
        folder_path.mkdir(parents=True, exist_ok=True)
        vector_store.save_local(str(folder_path))
        return vector_store

    def load_folder_doc_index(self, session_id: str, folder_id: str) -> Optional[FAISS]:
        folder_path = self._get_folder_vector_db_path(session_id, folder_id)
        if not folder_path.exists():
            return None
        try:
            embeddings = self.get_embeddings()
            return FAISS.load_local(
                str(folder_path),
                embeddings,
                allow_dangerous_deserialization=True,
            )
        except Exception:
            return None