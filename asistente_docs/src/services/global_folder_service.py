"""
Global Folder Service for managing the global document folder.
Handles indexing, configuration persistence, and document management
for a folder shared across all chats.
"""

import json
import hashlib
import os
import uuid
import shutil
from pathlib import Path
from typing import List, Dict, Optional, Any
from datetime import datetime

from ..core.config import settings
from ..core.vector_store import VectorStoreManager
from ..core.document_processor import DocumentProcessor
from ..core.folder_connector import DocumentHashRegistry, PDFFileLister


class GlobalFolderService:
    """Service for managing the global folder and its documents"""

    def __init__(self):
        self.config_path = settings.GLOBAL_FOLDER_CONFIG_PATH
        self.vector_store = VectorStoreManager()
        self.processor = DocumentProcessor()
        self.hash_registry = DocumentHashRegistry()
        self.file_lister = PDFFileLister()

    def _now_iso(self) -> str:
        """Get current UTC timestamp in ISO format"""
        return datetime.utcnow().isoformat() + "Z"

    def _load_config(self) -> Optional[Dict[str, Any]]:
        """Load global folder configuration from JSON"""
        if not self.config_path.exists():
            return None

        try:
            with open(self.config_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return None

    def _save_config(self, config: Dict[str, Any]) -> None:
        """Save global folder configuration to JSON"""
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.config_path, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=2, ensure_ascii=False)

    def get_global_folder_config(self) -> Optional[Dict[str, Any]]:
        """Get current global folder configuration"""
        return self._load_config()

    def get_global_doc_ids(self) -> List[str]:
        """Get list of document IDs indexed in the global folder"""
        config = self._load_config()
        if not config or not config.get("enabled", False):
            return []

        documents = config.get("documents", [])
        return [doc["doc_id"] for doc in documents if doc.get("status") == "indexed"]

    def set_global_folder(self, folder_path: str, force_reindex: bool = False) -> Dict[str, Any]:
        """
        Configure and index a global folder.

        Args:
            folder_path: Absolute path to folder containing PDFs
            force_reindex: If True, reindex even if already configured

        Returns:
            Dict with indexing results

        Raises:
            ValueError: If folder is invalid or inaccessible
        """
        # Validate folder path
        folder = Path(folder_path)

        if not folder.exists():
            raise ValueError(f"Folder does not exist: {folder_path}")

        if not folder.is_dir():
            raise ValueError(f"Path is not a directory: {folder_path}")

        if not os.access(folder, os.R_OK):
            raise ValueError(f"No read permissions for: {folder_path}")

        # List PDFs in folder
        pdf_files = self.file_lister.iter_pdfs(folder, recursive=True)

        if not pdf_files:
            raise ValueError(f"No PDF files found in folder: {folder_path}")

        if len(pdf_files) > settings.GLOBAL_FOLDER_MAX_DOCS:
            raise ValueError(
                f"Folder contains {len(pdf_files)} PDFs, "
                f"maximum allowed is {settings.GLOBAL_FOLDER_MAX_DOCS}"
            )

        # Check if we need to clean up old configuration
        old_config = self._load_config()
        if old_config and old_config.get("folder_path") != folder_path:
            # Different folder, cleanup old vector stores
            self._cleanup_global_vectors()

        # Index all PDFs
        result = self.index_global_folder(folder_path, pdf_files, force_reindex)

        return result

    def index_global_folder(
        self,
        folder_path: str,
        pdf_files: Optional[List[Path]] = None,
        force_reindex: bool = False
    ) -> Dict[str, Any]:
        """
        Index all PDFs in the global folder.

        Args:
            folder_path: Path to folder
            pdf_files: Optional list of PDF paths (if None, will discover)
            force_reindex: Force reindexing of all files

        Returns:
            Dict with indexing results
        """
        folder = Path(folder_path)

        # Discover PDFs if not provided
        if pdf_files is None:
            pdf_files = self.file_lister.iter_pdfs(folder, recursive=True)

        indexed_docs = []
        added_count = 0
        skipped_count = 0
        error_count = 0
        errors = []
        total_chunks = 0

        for pdf_path in pdf_files:
            try:
                # Compute file hash
                file_hash = self._compute_file_hash(pdf_path)

                # Check if already indexed (unless force_reindex)
                if not force_reindex and self.hash_registry.hash_exists(file_hash):
                    # Document already processed, just add reference
                    existing_doc = self.hash_registry.get_document_by_hash(file_hash)
                    if existing_doc:
                        indexed_docs.append({
                            "doc_id": existing_doc["doc_id"],
                            "filename": pdf_path.name,
                            "file_path": str(pdf_path),
                            "file_hash": file_hash,
                            "chunks_count": existing_doc.get("chunks_count", 0),
                            "status": "indexed",
                            "indexed_at": existing_doc.get("indexed_at", self._now_iso()),
                        })
                        skipped_count += 1
                        total_chunks += existing_doc.get("chunks_count", 0)
                        continue

                # Process the PDF
                doc_id = f"doc_{uuid.uuid4().hex[:16]}"

                try:
                    # Llamar igual que en chat_documents_service (que funciona)
                    doc_id_returned, chunks = self.processor.process_pdf(
                        pdf_path=pdf_path,
                        doc_id=doc_id,
                        chat_session_id="global",
                    )
                except Exception as process_error:
                    errors.append({
                        "file": pdf_path.name,
                        "error": f"Error processing PDF: {str(process_error)}"
                    })
                    error_count += 1
                    continue

                if not chunks or len(chunks) == 0:
                    errors.append({
                        "file": pdf_path.name,
                        "error": "No text extracted from PDF (may be scanned image or empty)"
                    })
                    error_count += 1
                    continue

                # Create vector store with special "global" session_id
                self.vector_store.create_vector_store(
                    session_id="global",
                    doc_id=doc_id,
                    chunks=chunks,
                    filename=pdf_path.name,
                )

                # Register in hash registry
                self.hash_registry.register_document(
                    doc_id=doc_id,
                    file_hash=file_hash,
                    filename=pdf_path.name,
                    file_path=str(pdf_path),
                    collection="global",  # Collection tag para documentos globales
                    pages=0,  # Opcional
                    chunks_count=len(chunks),
                )

                # Add to indexed docs
                indexed_docs.append({
                    "doc_id": doc_id,
                    "filename": pdf_path.name,
                    "file_path": str(pdf_path),
                    "file_hash": file_hash,
                    "chunks_count": len(chunks),
                    "status": "indexed",
                    "indexed_at": self._now_iso(),
                })

                added_count += 1
                total_chunks += len(chunks)

            except Exception as e:
                errors.append({"file": pdf_path.name, "error": str(e)})
                error_count += 1
                continue

        # Save configuration
        config = {
            "folder_path": str(folder),
            "enabled": True,
            "indexed_at": self._now_iso(),
            "last_sync_at": self._now_iso(),
            "documents": indexed_docs,
            "stats": {
                "total_documents": len(indexed_docs),
                "total_chunks": total_chunks,
                "last_error": errors[-1] if errors else None,
            },
        }
        self._save_config(config)

        return {
            "folder_path": str(folder),
            "added": added_count,
            "skipped": skipped_count,
            "errors": error_count,
            "total_documents": len(indexed_docs),
            "total_chunks": total_chunks,
            "error_details": errors,
        }

    def remove_global_folder(self) -> bool:
        """
        Remove global folder configuration and cleanup vector stores.

        Returns:
            True if successful
        """
        # Cleanup vector stores
        self._cleanup_global_vectors()

        # Remove configuration file
        if self.config_path.exists():
            self.config_path.unlink()

        return True

    def _cleanup_global_vectors(self) -> None:
        """Delete all vector stores for global folder"""
        global_vector_dir = settings.VECTOR_DB_DIR / "global"
        if global_vector_dir.exists():
            shutil.rmtree(global_vector_dir, ignore_errors=True)

    @staticmethod
    def _compute_file_hash(file_path: Path) -> str:
        """Compute SHA256 hash of a file"""
        sha256_hash = hashlib.sha256()
        with open(file_path, "rb") as f:
            for byte_block in iter(lambda: f.read(4096), b""):
                sha256_hash.update(byte_block)
        return sha256_hash.hexdigest()
