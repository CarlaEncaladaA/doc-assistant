"""
Vector store management for document embeddings
"""
import pickle
from pathlib import Path
from typing import Dict, Any, List, Optional
from datetime import datetime

from langchain_community.vectorstores import FAISS
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain.schema import Document

from .config import settings


class VectorStoreManager:
    """Manages FAISS vector stores and embeddings."""

    def __init__(self):
        self.embeddings = None
        self._metadata_cache: Dict[str, Dict] = {}
        self._chat_vector_cache: Dict[str, FAISS] = {}  # cache RAM por chat
        self._load_metadata()

    # ----------------------------------------------------------
    def _get_vector_db_path(self, doc_id: str) -> Path:
        return settings.VECTOR_DB_DIR / doc_id

    def _get_chat_vector_db_path(self, chat_id: str) -> Path:
        return settings.VECTOR_DB_DIR / "chats" / chat_id

    def _get_metadata_path(self) -> Path:
        return settings.CACHE_DIR / "metadata.pkl"

    # ----------------------------------------------------------
    def get_embeddings(self) -> HuggingFaceEmbeddings:
        if self.embeddings is None:
            self.embeddings = HuggingFaceEmbeddings(
                model_name=settings.EMBEDDING_MODEL,
                model_kwargs={'device': 'cpu'},
                encode_kwargs={'normalize_embeddings': True}
            )
        return self.embeddings

    # ----------------------------------------------------------
    def _load_metadata(self):
        metadata_path = self._get_metadata_path()
        if metadata_path.exists():
            try:
                with open(metadata_path, 'rb') as f:
                    self._metadata_cache = pickle.load(f)
            except:
                self._metadata_cache = {}

    def _save_metadata(self):
        metadata_path = self._get_metadata_path()
        with open(metadata_path, 'wb') as f:
            pickle.dump(self._metadata_cache, f)

    # ----------------------------------------------------------
    # FAISS por documento
    # ----------------------------------------------------------
    def document_exists(self, doc_id: str) -> bool:
        return self._get_vector_db_path(doc_id).exists()

    def create_vector_store(self, doc_id: str, documents: List[Document], filename: str) -> FAISS:
        embeddings = self.get_embeddings()
        vector_store = FAISS.from_documents(documents, embeddings)

        vector_db_path = self._get_vector_db_path(doc_id)
        vector_db_path.mkdir(parents=True, exist_ok=True)
        vector_store.save_local(str(vector_db_path))

        self._metadata_cache[doc_id] = {
            "filename": filename,
            "created_at": datetime.now().isoformat(),
            "num_chunks": len(documents),
            "total_chars": sum(len(doc.page_content) for doc in documents)
        }
        self._save_metadata()
        return vector_store

    def load_vector_store(self, doc_id: str) -> Optional[FAISS]:
        vector_db_path = self._get_vector_db_path(doc_id)

        if not vector_db_path.exists():
            return None

        try:
            embeddings = self.get_embeddings()
            return FAISS.load_local(
                str(vector_db_path),
                embeddings,
                allow_dangerous_deserialization=True
            )
        except:
            return None

        # ----------------------------------------------------------
    # FAISS combinado (fallback global)
    # ----------------------------------------------------------
    def get_combined_vector_store(self, doc_ids: List[str]) -> Optional[FAISS]:
        """
        Construye un índice combinado a partir de varios doc_ids.
        Ignora silenciosamente los documentos cuyo índice FAISS no exista
        o no se pueda cargar. Devuelve None solo si ninguno se pudo cargar.
        """
        if not doc_ids:
            return None

        base: Optional[FAISS] = None

        for doc_id in doc_ids:
            store = self.load_vector_store(doc_id)
            if store is None:
                # índice de este doc no existe o está corrupto -> lo ignoramos
                continue

            if base is None:
                base = store
            else:
                base.merge_from(store)

        return base

    # ----------------------------------------------------------
    # FAISS por chat (persistente)
    # ----------------------------------------------------------
    def get_or_create_chat_vector_store(self, chat_id: str, doc_ids: List[str]) -> Optional[FAISS]:
        if chat_id in self._chat_vector_cache:
            return self._chat_vector_cache[chat_id]

        chat_path = self._get_chat_vector_db_path(chat_id)

        # ya existe
        if chat_path.exists():
            try:
                embeddings = self.get_embeddings()
                store = FAISS.load_local(
                    str(chat_path),
                    embeddings,
                    allow_dangerous_deserialization=True
                )
                self._chat_vector_cache[chat_id] = store
                return store
            except:
                pass

        # crear desde docs
        combined = self.get_combined_vector_store(doc_ids)
        if combined is None:
            return None

        chat_path.mkdir(parents=True, exist_ok=True)
        combined.save_local(str(chat_path))
        self._chat_vector_cache[chat_id] = combined

        return combined

    # ----------------------------------------------------------
    # Merge incremental (Fase 4)
    # ----------------------------------------------------------
    def merge_doc_into_chat_store(self, chat_id: str, doc_id: str) -> Optional[FAISS]:
        self._chat_vector_cache.pop(chat_id, None)

        doc_store = self.load_vector_store(doc_id)
        if doc_store is None:
            return None

        chat_path = self._get_chat_vector_db_path(chat_id)
        embeddings = self.get_embeddings()

        if chat_path.exists():
            try:
                chat_store = FAISS.load_local(
                    str(chat_path),
                    embeddings,
                    allow_dangerous_deserialization=True
                )
                chat_store.merge_from(doc_store)
                chat_store.save_local(str(chat_path))
                self._chat_vector_cache[chat_id] = chat_store
                return chat_store
            except:
                pass

        chat_path.mkdir(parents=True, exist_ok=True)
        doc_store.save_local(str(chat_path))
        self._chat_vector_cache[chat_id] = doc_store

        return doc_store

    # ----------------------------------------------------------
    # Delete
    # ----------------------------------------------------------
    def delete_vector_store(self, doc_id: str) -> bool:
        try:
            path = self._get_vector_db_path(doc_id)
            if path.exists():
                import shutil
                shutil.rmtree(path)

            self._metadata_cache.pop(doc_id, None)
            self._save_metadata()
            return True
        except:
            return False

    # ----------------------------------------------------------
    # List
    # ----------------------------------------------------------
    def list_documents(self) -> List[Dict]:
        result = []
        for doc_id, metadata in self._metadata_cache.items():
            result.append({
                "id": doc_id,
                "filename": metadata.get("filename"),
                "created_at": metadata.get("created_at"),
                "num_chunks": metadata.get("num_chunks"),
                "total_chars": metadata.get("total_chars"),
                "exists": self.document_exists(doc_id)
            })
        return sorted(result, key=lambda x: x["created_at"], reverse=True)
    
        # ======================================================
    #  METADATOS DE DOCUMENTO
    # ======================================================
    def get_document_metadata(self, doc_id: str) -> Optional[Dict[str, Any]]:
        """
        Devuelve el diccionario de metadatos de un documento:
        {
            "filename": str,
            "created_at": str,
            "num_chunks": int,
            "total_chars": int
        }
        """
        return self._metadata_cache.get(doc_id)

    # ======================================================
    #  ÍNDICE A NIVEL DE CARPETA (DOC-LEVEL)
    # ======================================================
    def _get_folder_vector_db_path(self, folder_id: str) -> Path:
        """
        Carpeta donde se almacena el índice FAISS a nivel de documento
        para una carpeta conectada.
        """
        return settings.VECTOR_DB_DIR / "folders" / folder_id

    def create_folder_doc_index(self, folder_id: str, docs: List[Document]) -> FAISS:
        """
        Crea un índice FAISS de 'documentos representativos' para una carpeta.
        Cada Document debe tener en metadata["doc_id"] el ID del documento real.
        """
        embeddings = self.get_embeddings()
        vector_store = FAISS.from_documents(docs, embeddings)

        folder_path = self._get_folder_vector_db_path(folder_id)
        folder_path.mkdir(parents=True, exist_ok=True)
        vector_store.save_local(str(folder_path))

        return vector_store

    def load_folder_doc_index(self, folder_id: str) -> Optional[FAISS]:
        """
        Carga el índice FAISS a nivel de documento para una carpeta conectada.
        """
        folder_path = self._get_folder_vector_db_path(folder_id)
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