"""
LLM implementation using LangChain's native Ollama integration (2026 best practice)

This module provides local LLM support using Ollama, following the pattern:
- No external APIs required
- Fully local inference
- LangChain integration for seamless RAG
"""
from typing import Optional
from langchain_community.llms import Ollama
from ..core.config import settings


def get_local_llm() -> Optional[Ollama]:
    """
    Factory function to create a local Ollama LLM instance.
    
    This follows 2026 best practices for local-first RAG:
    - Uses LangChain's native Ollama integration
    - No custom HTTP handling needed
    - Automatic streaming support
    - Better error handling
    
    Returns:
        Ollama instance if LLM is enabled, None otherwise
    
    Example:
        >>> llm = get_local_llm()
        >>> llm.invoke("What is the capital of France?")
        "Paris is the capital of France."
    """
    if not getattr(settings, "LLM_ENABLED", True):
        return None
    
    # Extract base URL (remove /api/generate if present)
    base_url = settings.LOCAL_API_URL
    if "/api/generate" in base_url:
        base_url = base_url.replace("/api/generate", "")
    
    return Ollama(
        model=settings.DEFAULT_MODEL,
        base_url=base_url,
        temperature=settings.LLM_TEMPERATURE,
        num_predict=settings.LLM_MAX_TOKENS,
        timeout=settings.LLM_TIMEOUT,
    )


# Backward compatibility wrapper
class LocalAPILLM:
    """
    Legacy wrapper for backward compatibility with existing code.
    
    New code should use get_local_llm() directly for clarity.
    This class ensures existing routes.py and other modules continue to work.
    """
    def __new__(cls):
        llm = get_local_llm()
        
        if llm is None:
            # Return a dummy LLM when Ollama is disabled
            class DisabledLLM:
                """Dummy LLM that returns a disabled message"""
                
                def invoke(self, *args, **kwargs):
                    return "🟡 Ollama está desactivado. Activa LLM_ENABLED=1 para usar el razonamiento local."
                
                def __call__(self, *args, **kwargs):
                    return self.invoke(*args, **kwargs)
            
            return DisabledLLM()
        
        return llm


# Export for convenience
__all__ = ["get_local_llm", "LocalAPILLM"]
