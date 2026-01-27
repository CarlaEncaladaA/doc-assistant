"""
Minimal custom LLM for local/remote Ollama (/api/generate)
"""
import asyncio
import json
import httpx
from typing import List, Optional, Any

from langchain.llms.base import LLM
from langchain.callbacks.manager import CallbackManagerForLLMRun

from ..core.config import settings


USE_STREAM = True  # Toggle streaming here


class LocalAPILLM(LLM):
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

        if not getattr(settings, "LLM_ENABLED", True):
            return "🟡 LLM disabled."

        payload = {
            "model": self.model_name,
            "prompt": prompt,
            "system": "Responde únicamente en español. Todas tus respuestas deben estar en español, sin importar el idioma de la pregunta del usuario.",
            "stream": USE_STREAM,
        }

        timeout = httpx.Timeout(
            connect=settings.LLM_CONNECT_TIMEOUT,
            read=settings.LLM_TIMEOUT,
            write=settings.LLM_TIMEOUT,
            pool=settings.LLM_TIMEOUT,
        )

        try:
            with httpx.Client(timeout=timeout) as client:
                if USE_STREAM:
                    return self._stream(client, payload)

                response = client.post(self.api_url, json=payload)
                response.raise_for_status()
                return response.json().get("response", "").strip()

        except httpx.TimeoutException:
            return "Ups, la respuesta tardó demasiado. Vuelve a intentarlo en unos segundos."
        except httpx.RequestError as e:
            return f"❌ Ollama connection error: {e}"
        except Exception as e:
            return f"❌ LLM error: {e}"

    # ------------------------------------------------------------------

    def _stream(self, client: httpx.Client, payload: dict) -> str:
        full_text = ""

        try:
            with client.stream("POST", self.api_url, json=payload) as response:
                response.raise_for_status()

                for line in response.iter_text():
                    if not line.strip():
                        continue
                    try:
                        data = json.loads(line)
                        full_text += data.get("response", "")
                    except json.JSONDecodeError:
                        continue

            return self._clean_text(full_text)

        #except Exception as e:
            #return f"❌ Streaming error: {e}"
        except asyncio.TimeoutError:
            return "Ups, la respuesta tardó demasiado. Vuelve a intentarlo en unos segundos."

    # ------------------------------------------------------------------

    @staticmethod
    def _clean_text(text: str) -> str:
        for token in ("**", "*", "###", "##", "#", "`"):
            text = text.replace(token, "")
        return text.strip()

    @property
    def _identifying_params(self) -> dict:
        return {
            "model": self.model_name,
            "api_url": self.api_url,
            "stream": USE_STREAM,
        }
