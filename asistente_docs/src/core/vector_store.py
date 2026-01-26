"""
Vector store management for document embeddings
"""
import pickle
import logging
from pathlib import Path
from typing import Dict, Any, List, Optional
from datetime import datetime

from langchain_community.vectorstores import FAISS
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain.schema import Document

from .config import settings

# Configure logging
logger = logging.getLogger(__name__)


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
        """Load metadata from disk with error handling"""
        metadata_path = self._get_metadata_path()
        if metadata_path.exists():
            try:
                with open(metadata_path, 'rb') as f:
                    self._metadata_cache = pickle.load(f)
                logger.info(f"Loaded metadata for {len(self._metadata_cache)} documents")
            except Exception as e:
                logger.error(f"Error loading metadata: {e}")
                self._metadata_cache = {}
        else:
            self._metadata_cache = {}

    def _save_metadata(self):
        """Save metadata to disk with error handling"""
        try:
            metadata_path = self._get_metadata_path()
            metadata_path.parent.mkdir(parents=True, exist_ok=True)
            with open(metadata_path, 'wb') as f:
                pickle.dump(self._metadata_cache, f)
            logger.debug(f"Saved metadata for {len(self._metadata_cache)} documents")
        except Exception as e:
            logger.error(f"Error saving metadata: {e}")

    # ----------------------------------------------------------
    # FAISS por documento
    # ----------------------------------------------------------
    def document_exists(self, doc_id: str) -> bool:
        return self._get_vector_db_path(doc_id).exists()

    def create_vector_store(self, doc_id: str, documents: List[Document], filename: str) -> FAISS:
        """Create FAISS vector store with enhanced metadata tracking"""
        try:
            embeddings = self.get_embeddings()
            
            # Ensure all documents have proper metadata
            for doc in documents:
                if 'doc_id' not in doc.metadata:
                    doc.metadata['doc_id'] = doc_id
                if 'filename' not in doc.metadata:
                    doc.metadata['filename'] = filename
            
            logger.info(f"Creating vector store for {doc_id} with {len(documents)} chunks")
            vector_store = FAISS.from_documents(documents, embeddings)

            vector_db_path = self._get_vector_db_path(doc_id)
            vector_db_path.mkdir(parents=True, exist_ok=True)
            vector_store.save_local(str(vector_db_path))

            # Store enhanced metadata
            self._metadata_cache[doc_id] = {
                "filename": filename,
                "created_at": datetime.now().isoformat(),
                "num_chunks": len(documents),
                "total_chars": sum(len(doc.page_content) for doc in documents),
                "avg_chunk_size": sum(len(doc.page_content) for doc in documents) // len(documents) if documents else 0
            }
            self._save_metadata()
            
            logger.info(f"Successfully created vector store for {doc_id}")
            return vector_store
            
        except Exception as e:
            logger.error(f"Error creating vector store for {doc_id}: {e}")
            raise

    def load_vector_store(self, doc_id: str) -> Optional[FAISS]:
        """Load vector store with improved error handling"""
        vector_db_path = self._get_vector_db_path(doc_id)

        if not vector_db_path.exists():
            logger.warning(f"Vector store not found for doc_id: {doc_id}")
            return None

        try:
            embeddings = self.get_embeddings()
            logger.debug(f"Loading vector store for {doc_id}")
            return FAISS.load_local(
                str(vector_db_path),
                embeddings,
                allow_dangerous_deserialization=True
            )
        except Exception as e:
            logger.error(f"Error loading vector store for {doc_id}: {e}")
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
            logger.warning("No doc_ids provided to get_combined_vector_store")
            return None

        base: Optional[FAISS] = None
        loaded_count = 0
        failed_count = 0

        for doc_id in doc_ids:
            store = self.load_vector_store(doc_id)
            if store is None:
                # índice de este doc no existe o está corrupto -> lo ignoramos
                failed_count += 1
                continue

            if base is None:
                base = store
            else:
                try:
                    base.merge_from(store)
                except Exception as e:
                    logger.error(f"Error merging vector store {doc_id}: {e}")
                    failed_count += 1
                    continue
            
            loaded_count += 1

        logger.info(f"Combined vector store: {loaded_count} loaded, {failed_count} failed")
        return base

    # ----------------------------------------------------------
    # FAISS por chat (persistente)
    # ----------------------------------------------------------
    def get_or_create_chat_vector_store(self, chat_id: str, doc_ids: List[str]) -> Optional[FAISS]:
        """Get or create chat vector store with caching and error recovery"""
        # Check cache first
        if chat_id in self._chat_vector_cache:
            logger.debug(f"Using cached vector store for chat {chat_id}")
            return self._chat_vector_cache[chat_id]

        chat_path = self._get_chat_vector_db_path(chat_id)

        # Try to load existing store
        if chat_path.exists():
            try:
                embeddings = self.get_embeddings()
                store = FAISS.load_local(
                    str(chat_path),
                    embeddings,
                    allow_dangerous_deserialization=True
                )
                self._chat_vector_cache[chat_id] = store
                logger.info(f"Loaded existing chat vector store for {chat_id}")
                return store
            except Exception as e:
                logger.error(f"Error loading chat vector store {chat_id}, will rebuild: {e}")
                pass

        # Create from docs
        combined = self.get_combined_vector_store(doc_ids)
        if combined is None:
            logger.warning(f"No valid vector stores found for chat {chat_id}")
            return None

        try:
            chat_path.mkdir(parents=True, exist_ok=True)
            combined.save_local(str(chat_path))
            self._chat_vector_cache[chat_id] = combined
            logger.info(f"Created new chat vector store for {chat_id}")
        except Exception as e:
            logger.error(f"Error saving chat vector store {chat_id}: {e}")
            return None

        return combined

    # ----------------------------------------------------------
    # Merge incremental (Fase 4)
    # ----------------------------------------------------------
    def merge_doc_into_chat_store(self, chat_id: str, doc_id: str) -> Optional[FAISS]:
        """Merge document into chat store with improved error handling"""
        # Clear cache to force refresh
        self._chat_vector_cache.pop(chat_id, None)

        doc_store = self.load_vector_store(doc_id)
        if doc_store is None:
            logger.error(f"Cannot merge: doc store {doc_id} not found")
            return None

        chat_path = self._get_chat_vector_db_path(chat_id)
        embeddings = self.get_embeddings()

        # Try to merge with existing chat store
        if chat_path.exists():
            try:
                chat_store = FAISS.load_local(
                    str(chat_path),
                    embeddings,
                    allow_dangerous_deserialization=True
                )
                logger.info(f"Merging doc {doc_id} into existing chat store {chat_id}")
                chat_store.merge_from(doc_store)
                chat_store.save_local(str(chat_path))
                self._chat_vector_cache[chat_id] = chat_store
                logger.info(f"Successfully merged doc {doc_id} into chat {chat_id}")
                return chat_store
            except Exception as e:
                logger.error(f"Error merging into chat store {chat_id}: {e}")
                # Continue to create new store as fallback
                pass

        # Create new chat store from doc store
        try:
            chat_path.mkdir(parents=True, exist_ok=True)
            doc_store.save_local(str(chat_path))
            self._chat_vector_cache[chat_id] = doc_store
            logger.info(f"Created new chat store {chat_id} from doc {doc_id}")
        except Exception as e:
            logger.error(f"Error creating chat store {chat_id}: {e}")
            return None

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

