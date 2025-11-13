"""
Custom LLM implementation for local API integration
"""
import httpx
import json
from typing import List, Optional, Any
from langchain.llms.base import LLM
from langchain.callbacks.manager import CallbackManagerForLLMRun

from ..core.config import settings

class LocalAPILLM(LLM):
    """Custom LLM for consuming local API at localhost:11434"""

    model_name: str = settings.DEFAULT_MODEL
    api_url: str = settings.LOCAL_API_URL
    temperature: float = settings.LLM_TEMPERATURE
    max_tokens: int = settings.LLM_MAX_TOKENS

    @property
    def _llm_type(self) -> str:
        return "local_api"

    def _call(
        self,
        prompt: str,
        stop: Optional[List[str]] = None,
        run_manager: Optional[CallbackManagerForLLMRun] = None,
        **kwargs: Any,
    ) -> str:
        """Make a call to the local API"""
        try:
            payload = {
                "model": self.model_name,
                "messages": [
                    {"role": "system", "content": "Eres un asistente útil y conciso que responde en español."},
                    {"role": "user", "content": prompt}
                ],
                "stream": False
            }

            # ⏱️ Timeout extendido (para evitar bloqueos)
            timeout = httpx.Timeout(
                connect=settings.LLM_TIMEOUT,
                read=settings.LLM_TIMEOUT,
                write=settings.LLM_TIMEOUT,
                pool=settings.LLM_TIMEOUT,
            )

            # ✅ Lectura por streaming
            with httpx.Client(timeout=timeout) as client:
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
                                if "message" in data and "content" in data["message"]:
                                    full_text += data["message"]["content"]
                            except Exception:
                                continue

                    return full_text.strip() if full_text else "Error: No se recibió respuesta del modelo"

        except httpx.ReadTimeout:
            return "❌ Error: El modelo de Ollama tardó demasiado en responder (timeout de lectura)."
        except httpx.ConnectTimeout:
            return "❌ Error: No se pudo conectar con Ollama en localhost:11434."
        except httpx.RequestError as e:
            return f"❌ Error de conexión con Ollama: {str(e)}"
        except httpx.HTTPStatusError as e:
            return f"❌ Error HTTP {e.response.status_code}: {e.response.text[:300]}"
        except Exception as e:
            return f"❌ Error inesperado: {str(e)}"

    @property
    def _identifying_params(self) -> dict:
        return {
            "model_name": self.model_name,
            "api_url": self.api_url,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens
        }