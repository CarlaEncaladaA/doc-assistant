"""
Service for connecting local PDF folders to chats.
Handles:
- Safe path resolution with root directory validation
- File hashing for deduplication
- Batch PDF ingestion with error handling
- Document registry management
"""

import hashlib
import json
import uuid
from pathlib import Path
from typing import List, Dict, Optional, Any, Tuple
from datetime import datetime

from .config import settings
from .document_processor import DocumentProcessor
from ..models.schemas import (
    ConnectFolderRequest,
    ConnectFolderResponse,
    DocumentStatus,
)


class FolderPathResolver:
    """Safe path resolver to prevent directory traversal attacks"""

    @staticmethod
    def resolve_safe_folder(root_dir: Path, relative_folder: str) -> Path:
        """
        Safely resolve a folder path relative to root_dir.
        
        Args:
            root_dir: The root directory (allowlist)
            relative_folder: Relative path to resolve
            
        Returns:
            Resolved Path object
            
        Raises:
            ValueError: If the resolved path escapes root_dir
        """
        root_dir = root_dir.resolve()
        target = (root_dir / relative_folder).resolve()

        # Check if target is within root_dir
        try:
            target.relative_to(root_dir)
        except ValueError:
            raise ValueError(
                f"Access denied: path '{relative_folder}' escapes root directory"
            )

        return target

    @staticmethod
    def validate_folder_exists(folder_path: Path) -> bool:
        """Check if folder exists and is a directory"""
        return folder_path.exists() and folder_path.is_dir()


class DocumentHashRegistry:
    """Manages a registry of document hashes to detect duplicates"""

    def __init__(self, registry_path: Optional[Path] = None):
        self.registry_path = registry_path or settings.DOCUMENTS_REGISTRY_PATH
        self.registry: Dict[str, Dict[str, Any]] = {}
        self._load()

    def _load(self) -> None:
        """Load registry from disk"""
        if self.registry_path.exists():
            try:
                with open(self.registry_path, "r", encoding="utf-8") as f:
                    self.registry = json.load(f)
            except Exception:
                self.registry = {}
        else:
            self.registry = {}

    def _save(self) -> None:
        """Save registry to disk"""
        self.registry_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.registry_path, "w", encoding="utf-8") as f:
            json.dump(self.registry, f, indent=2, ensure_ascii=False)

    @staticmethod
    def compute_file_hash(file_path: Path) -> str:
        """
        Compute SHA256 hash of a file without loading it entirely in memory.
        
        Args:
            file_path: Path to the file
            
        Returns:
            Hex-encoded hash string
        """
        sha256_hash = hashlib.sha256()
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(8192), b""):
                sha256_hash.update(chunk)
        return sha256_hash.hexdigest()

    def register_document(
        self,
        doc_id: str,
        file_hash: str,
        filename: str,
        file_path: str,
        collection: str,
        pages: int = 0,
        chunks_count: int = 0,
    ) -> None:
        """
        Register a document in the hash registry.
        
        Args:
            doc_id: Unique document ID
            file_hash: File hash (SHA256)
            filename: Original filename
            file_path: Full file path
            collection: Collection/category tag
            pages: Number of pages
            chunks_count: Number of chunks created
        """
        self.registry[file_hash] = {
            "doc_id": doc_id,
            "filename": filename,
            "file_path": file_path,
            "collection": collection,
            "pages": pages,
            "chunks_count": chunks_count,
            "created_at": datetime.utcnow().isoformat(),
            "updated_at": datetime.utcnow().isoformat(),
        }
        self._save()

    def get_document_by_hash(self, file_hash: str) -> Optional[Dict[str, Any]]:
        """Get document info by file hash"""
        return self.registry.get(file_hash)

    def hash_exists(self, file_hash: str) -> bool:
        """Check if hash exists in registry"""
        return file_hash in self.registry


class PDFFileLister:
    """Utility to list and validate PDF files"""

    @staticmethod
    def iter_pdfs(folder: Path, recursive: bool = True) -> List[Path]:
        """
        Iterate over PDF files in a folder.

        Args:
            folder: Folder to search
            recursive: If True, search recursively (rglob), else only direct files

        Returns:
            List of Path objects for PDF files
        """
        if not folder.exists() or not folder.is_dir():
            return []

        # Use rglob for recursive search (works better on Windows)
        if recursive:
            pdfs = sorted(folder.rglob("*.pdf"))
        else:
            pdfs = sorted(folder.glob("*.pdf"))

        return [p for p in pdfs if p.is_file()]


class FolderConnector:
    """
    Main service for connecting folders of PDFs to chats.
    Orchestrates:
    - Path validation
    - PDF discovery
    - Hash-based deduplication
    - Document ingestion
    - Chat association
    """

    def __init__(self):
        self.processor = DocumentProcessor()
        self.path_resolver = FolderPathResolver()
        self.hash_registry = DocumentHashRegistry()
        self.file_lister = PDFFileLister()

    def connect_folder_to_chat(
        self,
        chat_id: str,
        relative_folder: str,
        collection: Optional[str] = None,
        recursive: bool = True,
        reindex: bool = False,
        chat_manager: Optional[Any] = None,
        vector_store_manager: Optional[Any] = None,
    ) -> ConnectFolderResponse:
        """
        Connect a local folder of PDFs to a chat.
        
        Args:
            chat_id: Target chat ID
            relative_folder: Relative path within PDF_ROOT_DIR
            collection: Optional tag (defaults to folder name)
            recursive: Search recursively for PDFs
            reindex: Force reindex even if hash matches
            chat_manager: Chat manager instance
            vector_store_manager: Vector store manager instance
            
        Returns:
            ConnectFolderResponse with results and per-file status
        """
        response = ConnectFolderResponse(
            chat_id=chat_id,
            collection=collection or relative_folder,
            added=0,
            skipped=0,
            associated_existing=0,
            errors=[],
            documents=[],
        )

        # 1) Validate and resolve folder path
        try:
            target_folder = self.path_resolver.resolve_safe_folder(
                settings.PDF_ROOT_DIR, relative_folder
            )

            if not self.path_resolver.validate_folder_exists(target_folder):
                response.errors.append(
                    {
                        "file": relative_folder,
                        "error": "Folder does not exist or is not a directory",
                    }
                )
                return response
        except ValueError as e:
            response.errors.append({"file": relative_folder, "error": str(e)})
            return response

        # 2) List all PDFs in folder
        pdf_files = self.file_lister.iter_pdfs(target_folder, recursive=recursive)

        if not pdf_files:
            response.errors.append(
                {"file": relative_folder, "error": "No PDF files found in folder"}
            )
            return response

        if len(pdf_files) > settings.MAX_PDFS_PER_CHAT:
            response.errors.append(
                {
                    "file": relative_folder,
                    "error": f"Folder contains {len(pdf_files)} PDFs, "
                    f"maximum allowed is {settings.MAX_PDFS_PER_CHAT}",
                }
            )
            return response

        # 3) Process each PDF
        for pdf_path in pdf_files:
            file_result = self._process_single_pdf(
                pdf_path,
                chat_id,
                collection or relative_folder,
                reindex,
                chat_manager,
                vector_store_manager,
            )

            # Update response counters
            response.added += file_result.get("added", 0)
            response.skipped += file_result.get("skipped", 0)
            response.associated_existing += file_result.get("associated_existing", 0)

            if file_result.get("error"):
                response.errors.append(
                    {"file": pdf_path.name, "error": file_result["error"]}
                )
            else:
                response.documents.append(
                    DocumentStatus(
                        doc_id=file_result["doc_id"],
                        filename=file_result["filename"],
                        collection=collection or relative_folder,
                        status=file_result["status"],
                        chunks_count=file_result.get("chunks_count", 0),
                    )
                )

        return response

    def _process_single_pdf(
        self,
        pdf_path: Path,
        chat_id: str,
        collection: str,
        reindex: bool,
        chat_manager: Optional[Any] = None,
        vector_store_manager: Optional[Any] = None,
    ) -> Dict[str, Any]:
        """
        Process a single PDF file.
        
        Returns dict with:
        - doc_id, filename, status
        - added/skipped/associated_existing counters
        - error (if any)
        - chunks_count (if added)
        """
        try:
            # Compute hash
            file_hash = self.hash_registry.compute_file_hash(pdf_path)

            # Check if already indexed
            existing_doc = self.hash_registry.get_document_by_hash(file_hash)

            if existing_doc and not reindex:
                # Document already exists, just associate to chat
                doc_id = existing_doc["doc_id"]
                if chat_manager:
                    try:
                        chat_manager.attach_document_to_chat(
                            chat_id=chat_id,
                            doc_id=doc_id,
                            filename=pdf_path.name,
                            chunks_created=existing_doc.get("chunks_count", 0),
                        )
                    except Exception:
                        pass  # May already be associated

                return {
                    "doc_id": doc_id,
                    "filename": pdf_path.name,
                    "status": "associated",
                    "associated_existing": 1,
                }

            # New document or reindex requested
            doc_id = str(uuid.uuid4())

            # Process PDF
            returned_id, chunks = self.processor.process_pdf(pdf_path, doc_id=doc_id)
            chunks_count = len(chunks)

            # ✅ Create vector store if manager available
            if vector_store_manager:
                # Opción B: signature correcta
                if not vector_store_manager.document_exists(session_id=chat_id, doc_id=doc_id):
                    vector_store_manager.create_vector_store(
                        session_id=chat_id,
                        doc_id=doc_id,
                        chunks=chunks,
                        filename=pdf_path.name,
                    )

            # Associate to chat
            if chat_manager:
                chat_manager.attach_document_to_chat(
                    chat_id=chat_id,
                    doc_id=doc_id,
                    filename=pdf_path.name,
                    chunks_created=chunks_count,
                )

            # Register in hash registry
            self.hash_registry.register_document(
                doc_id=doc_id,
                file_hash=file_hash,
                filename=pdf_path.name,
                file_path=str(pdf_path),
                collection=collection,
                pages=len(chunks),  # Approximate
                chunks_count=chunks_count,
            )

            return {
                "doc_id": doc_id,
                "filename": pdf_path.name,
                "status": "added",
                "added": 1,
                "chunks_count": chunks_count,
            }

        except Exception as e:
            return {
                "doc_id": None,
                "filename": pdf_path.name,
                "status": "error",
                "error": str(e),
            }
