"""
Data models and schemas for the Document Assistant
"""
#from ..utils.llm import LocalAPILLM
from .schemas import QueryRequest, QueryResponse, UploadResponse, DocumentInfo, HealthResponse, ErrorResponse
# + imports arriba

__all__ = ['LocalAPILLM', 'QueryRequest', 'QueryResponse', 'UploadResponse', 'DocumentInfo', 'HealthResponse', 'ErrorResponse']