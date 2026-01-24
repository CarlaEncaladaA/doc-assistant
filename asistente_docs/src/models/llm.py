"""
Custom LLM implementation for remote/local Ollama API (api/generate)
"""
import httpx
import json
from typing import List, Optional, Any
from langchain.llms.base import LLM
from langchain.callbacks.manager import CallbackManagerForLLMRun

from ..core.config import settings

# Cambia esto si quieres usar streaming real
USE_STREAM = False   # Puedes poner True cuando quieras probar streaming


class LocalAPILLM(LLM):
    """Custom LLM for consuming local or remote Ollama API using /api/generate"""

    model_name: str = settings.DEFAULT_MODEL
    api_url: str = settings.LOCAL_API_URL
    temperature: float = settings.LLM_TEMPERATURE
    max_tokens: int = settings.LLM_MAX_TOKENS

    @property
    def _llm_type(self) -> str:
        return "local_api"

    # ======================================================================
    #  MÉTODO PRINCIPAL
    # ======================================================================
    def _call(
        self,
        prompt: str,
        stop: Optional[List[str]] = None,
        run_manager: Optional[CallbackManagerForLLMRun] = None,
        **kwargs: Any,
    ) -> str:
        """
        Call to /api/generate (Ollama)
        Compatible con servidor local o servidor remoto.
        """

        if not getattr(settings, "LLM_ENABLED", True):
            return "🟡 Ollama está desactivado. Puedo recuperar fragmentos, pero no generar respuesta."
        # ------------------------------------------------------
        # Prompt en español, conciso, sin markdown
        # ------------------------------------------------------
        formatted_prompt = (
            "Responde SIEMPRE en español latino neutro.\n"
            "Da respuestas claras, bien estructuradas y concisas.\n"
            "No uses formato markdown (no asteriscos, no títulos, no código).\n"
            "Limita tu respuesta a un máximo de 10 líneas.\n\n"
            "Mensaje del usuario:\n"
            f"{prompt}\n\n"
            "Respuesta del asistente en español (sin markdown):\n"
        )

        payload = {
            "model": self.model_name,
            "prompt": formatted_prompt,
            "stream": USE_STREAM
        }

        # ------------------------------------------------------
        # Timeout según la configuración
        # ------------------------------------------------------
        timeout = httpx.Timeout(
            #connect=settings.LLM_TIMEOUT,
            connect=settings.LLM_CONNECT_TIMEOUT,
            read=settings.LLM_TIMEOUT,
            write=settings.LLM_TIMEOUT,
            pool=settings.LLM_TIMEOUT,
        )

        # ------------------------------------------------------
        # 3) Realizar la petición
        # ------------------------------------------------------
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
                text = data.get("response", "").strip()

                # Limpieza básica de markdown
                for md_token in ["**", "*", "###", "##", "#", "`"]:
                    text = text.replace(md_token, "")

                return text.strip()

        except httpx.ReadTimeout:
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