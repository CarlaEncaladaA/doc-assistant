"""
LLM implementation using LangChain's native Ollama integration (2026 best practice)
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
    """
    if not getattr(settings, "LLM_ENABLED", True):
        return None
    
    return Ollama(
        model=settings.DEFAULT_MODEL,
        base_url=settings.LOCAL_API_URL.replace("/api/generate", ""),  # Ollama base URL
        temperature=settings.LLM_TEMPERATURE,
        num_predict=settings.LLM_MAX_TOKENS,
        # Request timeout configuration
        timeout=settings.LLM_TIMEOUT,
    )


# Backward compatibility alias
class LocalAPILLM:
    """
    Legacy wrapper for compatibility.
    New code should use get_local_llm() directly.
    """
    def __new__(cls):
        llm = get_local_llm()
        if llm is None:
            # Return a dummy LLM that returns disabled message
            class DisabledLLM:
                def invoke(self, *args, **kwargs):
                    return "🟡 Ollama está desactivado. Puedo recuperar fragmentos, pero no generar respuesta."
                
                def __call__(self, *args, **kwargs):
                    return self.invoke(*args, **kwargs)
            
            return DisabledLLM()
        
        return llm
            return "❌ Error: El modelo de Ollama tardó demasiado en responder."
        except httpx.ConnectTimeout:
            return f"❌ Error: Ollama no responde en {self.api_url}"
        except httpx.HTTPStatusError as e:
            return f"❌ Error HTTP {e.response.status_code}: {e.response.text[:300]}"
        except httpx.RequestError as e:
            return f"❌ Error de conexión con Ollama: {str(e)}"
        except Exception as e:
            return f"❌ Error inesperado en LLM: {str(e)}"

    # ======================================================================
    #  STREAMING (si USE_STREAM = True)
    # ======================================================================
    def _call_streaming(self, client, payload):
        """
        Streaming real para Ollama.
        """
        try:
            with client.stream(
                "POST",
                self.api_url,
                json=payload,
                headers={"Content-Type": "application/json"}
            ) as response:

                response.raise_for_status()

                full_text = ""

                for chunk in response.iter_text():
                    if chunk.strip():
                        try:
                            data = json.loads(chunk)
                            if "response" in data:
                                full_text += data["response"]
                        except Exception:
                            continue

                # limpieza básica de markdown
                for md_token in ["**", "*", "###", "##", "#", "`"]:
                    full_text = full_text.replace(md_token, "")

                return full_text.strip()

        except Exception as e:
            return f"❌ Error durante streaming: {str(e)}"

    # ======================================================================
    @property
    def _identifying_params(self) -> dict:
        return {
            "model_name": self.model_name,
            "api_url": self.api_url,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
            "streaming_enabled": USE_STREAM
        }