"""
Custom LLM implementation for remote/local Ollama API (api/generate)
"""
import httpx
import json
from typing import List, Optional, Any
from langchain.llms.base import LLM
from langchain.callbacks.manager import CallbackManagerForLLMRun

from ..core.config import settings

USE_STREAM = False   # streaming opcional


class LocalAPILLM(LLM):
    """Custom LLM for consuming local or remote Ollama API using /api/generate"""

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

        # SISTEMA EN ESPAÑOL (siempre)
        formatted_prompt = (
            "### INSTRUCCIONES ###\n"
            "Responde SIEMPRE en español latino.\n"
            "Evita inglés completamente.\n"
            "Sé preciso, claro y profesional.\n\n"
            "### MENSAJE DEL USUARIO ###\n"
            f"{prompt}\n\n"
            "### RESPUESTA EN ESPAÑOL LATINO ###\n"
        )

        payload = {
            "model": self.model_name,
            "prompt": formatted_prompt,
            "stream": USE_STREAM
        }

        timeout = httpx.Timeout(
            connect=settings.LLM_TIMEOUT,
            read=settings.LLM_TIMEOUT,
            write=settings.LLM_TIMEOUT,
            pool=settings.LLM_TIMEOUT,
        )

        try:
            with httpx.Client(timeout=timeout) as client:

                if USE_STREAM:
                    return self._call_streaming(client, payload)

                response = client.post(
                    self.api_url,
                    json=payload,
                    headers={"Content-Type": "application/json"},
                )

                response.raise_for_status()

                data = response.json()
                return data.get("response", "").strip()

        except httpx.ReadTimeout:
            return "❌ Error: El modelo de Ollama tardó demasiado en responder."
        except httpx.ConnectTimeout:
            return f"❌ Error: No hay comunicación con Ollama en {self.api_url}"
        except httpx.HTTPStatusError as e:
            return f"❌ Error HTTP {e.response.status_code}: {e.response.text[:300]}"
        except httpx.RequestError as e:
            return f"❌ Error de conexión con Ollama: {str(e)}"
        except Exception as e:
            return f"❌ Error inesperado en LLM: {str(e)}"

    def _call_streaming(self, client, payload):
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
                        except:
                            continue

                return full_text.strip()

        except Exception as e:
            return f"❌ Error durante streaming: {str(e)}"

    @property
    def _identifying_params(self) -> dict:
        return {
            "model_name": self.model_name,
            "api_url": self.api_url,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
            "streaming_enabled": USE_STREAM
        }