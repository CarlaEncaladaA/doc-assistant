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