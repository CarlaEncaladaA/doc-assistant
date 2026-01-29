"""
Pydantic schemas for API requests and responses
"""
from typing import List, Optional, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field

class QueryRequest(BaseModel):
    """Request schema for document queries"""
    question: str = Field(
        ...,
        min_length=1,
        description="Pregunta que se hace sobre los documentos",
    )
    doc_ids: Optional[List[str]] = Field(
        None,
        description="IDs específicos de documentos (si None, usa los del chat o todos)"
    )
    k: int = Field(
        default=12,
        ge=1,
        le=40,
        description=(
            "Número de chunks a recuperar. Para PDFs largos (100+ páginas) suele "
            "funcionar mejor 8–16. Si subes demasiado, puedes saturar el contexto "
            "del LLM (depende del modelo)."
        ),
    )
    use_global_faiss: bool = Field(
        default=False,
        description="Si es True, fuerza a usar el índice FAISS global (modo /query)"
    )
    stream: bool = Field(
        default=True,
        description="Si es True, la respuesta se transmite en streaming"
    )

class QueryResponse(BaseModel):
    """Response schema for document queries"""
    answer: str = Field(..., description="Respuesta generada por el modelo")
    sources: List[str] = Field(default_factory=list, description="Archivos fuente usados")
    evidence: List[Dict[str, Any]] = Field(
        default_factory=list,
        description=(
            "Evidencias utilizadas para responder (opcional). Cada elemento incluye "
            "filename/page/chunk_index/snippet para depuración y trazabilidad."
        ),
    )
    doc_count: int = Field(..., description="Número de documentos considerados")
    processing_time: float = Field(..., description="Tiempo de procesamiento en segundos")

class UploadResponse(BaseModel):
    """Response schema for document uploads"""
    message: str = Field(..., description="Success message")
    document_id: str = Field(..., description="Unique identifier for the uploaded document")
    filename: str = Field(..., description="Original filename")
    chunks_created: int = Field(..., description="Number of text chunks created")
    processing_time: float = Field(..., description="Time taken to process the document in seconds")

class DocumentInfo(BaseModel):
    """Schema for document information"""
    id: str = Field(..., description="Document unique identifier")
    filename: str = Field(..., description="Original filename")
    created_at: str = Field(..., description="ISO timestamp when document was processed")
    num_chunks: int = Field(..., description="Number of text chunks")
    total_chars: int = Field(..., description="Total character count")
    exists: bool = Field(..., description="Whether the vector store exists on disk")

class HealthResponse(BaseModel):
    """Response schema for health check"""
    status: str = Field(..., description="Service status")
    timestamp: datetime = Field(default_factory=datetime.now, description="Current timestamp")
    version: str = Field(default="1.0.0", description="API version")
    features: Dict[str, Any] = Field(default_factory=dict, description="Available features")

class ErrorResponse(BaseModel):
    """Response schema for errors"""
    error: str = Field(..., description="Error message")
    detail: Optional[str] = Field(None, description="Detailed error information")
    timestamp: datetime = Field(default_factory=datetime.now, description="Error timestamp")


# ============================================================
# FOLDER CONNECTOR SCHEMAS
# ============================================================

class ConnectFolderRequest(BaseModel):
    """Request schema for connecting a folder of PDFs"""
    chat_id: str = Field(..., description="Target chat ID")
    relative_folder: str = Field(
        ...,
        description="Relative folder path inside PDF_ROOT_DIR (e.g., 'academic', 'research/papers')",
    )
    collection: Optional[str] = Field(
        None,
        description="Optional collection tag for grouping documents (defaults to folder name)",
    )
    recursive: bool = Field(
        default=True,
        description="If True, search recursively for PDFs; otherwise only direct children",
    )
    reindex: bool = Field(
        default=False,
        description="If True, force reindex even if file hash matches an existing document",
    )


class DocumentStatus(BaseModel):
    """Status of a single document in folder connection"""
    doc_id: str = Field(..., description="Unique document ID")
    filename: str = Field(..., description="Original filename")
    collection: str = Field(..., description="Collection/category tag")
    status: str = Field(
        ...,
        description="Status: 'added' (new), 'associated' (existing), or 'error'",
    )
    chunks_count: int = Field(
        default=0, description="Number of text chunks created (0 if associated/error)"
    )


class ConnectFolderResponse(BaseModel):
    """Response schema for folder connection"""
    chat_id: str = Field(..., description="Chat ID")
    collection: str = Field(..., description="Collection tag")
    added: int = Field(..., description="Number of newly added documents")
    skipped: int = Field(..., description="Number of skipped documents")
    associated_existing: int = Field(
        ..., description="Number of existing documents associated to chat"
    )
    errors: List[Dict[str, str]] = Field(
        default_factory=list, description="List of errors: [{file, error}, ...]"
    )
    documents: List[DocumentStatus] = Field(
        default_factory=list, description="Per-file status details"
    )
