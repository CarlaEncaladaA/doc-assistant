"""src/utils/llm.py

Minimal custom LLM wrapper for Ollama-compatible `/api/generate`.

Nota de calidad (RAG): cuando el parsing de *streaming* se hace con `iter_text()`
(trozos arbitrarios), es MUY fácil perder tokens (JSON cortado o múltiples JSON
en el mismo chunk). Eso termina en respuestas incompletas o vacías y se siente
como “no encontró” o “respondió cualquier cosa”.

Por eso aquí se parsea por líneas JSON (`iter_lines`) y se corta cuando llega
`done: true`.
"""
import asyncio
import json
import httpx
from typing import List, Optional, Any

from langchain.llms.base import LLM
from langchain.callbacks.manager import CallbackManagerForLLMRun

from ..core.config import settings


USE_STREAM = bool(getattr(settings, "LLM_STREAM", True))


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
            # Ollama toma hiperparámetros dentro de `options`.
            # Si no los enviamos, usa defaults (más creatividad => más alucinación).
            "options": {
                "temperature": float(self.temperature),
                "num_predict": int(self.max_tokens),
                "top_p": float(getattr(settings, "OLLAMA_TOP_P", 0.9)),
                "top_k": int(getattr(settings, "OLLAMA_TOP_K", 40)),
                "repeat_penalty": float(getattr(settings, "OLLAMA_REPEAT_PENALTY", 1.1)),
            },
        }

        if stop:
            # Ollama espera una lista en `stop` dentro de options
            payload.setdefault("options", {})
            payload["options"]["stop"] = stop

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
        """Consume streaming NDJSON de Ollama.

        Ollama típicamente devuelve una línea JSON por evento, por ejemplo:
        {"response": "hola", "done": false}\n
        Si se intenta `json.loads()` sobre chunks arbitrarios, se pierde contenido.
        """
        full_text = ""

        try:
            with client.stream("POST", self.api_url, json=payload) as response:
                response.raise_for_status()

                # `iter_lines()` entrega líneas completas (mejor para NDJSON)
                for raw in response.iter_lines():
                    if not raw:
                        continue

                    line = raw.decode("utf-8", errors="ignore") if isinstance(raw, (bytes, bytearray)) else str(raw)
                    line = line.strip()
                    if not line:
                        continue

                    try:
                        data = json.loads(line)
                        if data.get("error"):
                            return f"❌ Ollama error: {data['error']}"
                    except json.JSONDecodeError:
                        # Ignorar líneas corruptas, pero NO abandonar todo el stream.
                        continue

                    full_text += data.get("response", "") or ""
                    if data.get("done") is True:
                        break

            return self._clean_text(full_text)
        except (httpx.TimeoutException, asyncio.TimeoutError):
            return "Ups, la respuesta tardó demasiado. Vuelve a intentarlo en unos segundos."


    # ------------------------------------------------------------------

    @staticmethod
    def _clean_text(text: str) -> str:
        """
        ✅ FIX Bug C: Clean text but PRESERVE formatting for readability
        
        Keep markdown formatting like:
        - Paragraphs (double newlines)
        - Lists (bullets/numbers)
        - Bold/headers (but clean excessive ones)
        
        Only remove truly problematic patterns
        """
        # Remove excessive markdown headers (### or more)
        text = text.replace("###", "")
        text = text.replace("##", "")
        
        # Keep single # for main titles but remove excessive ones
        import re
        text = re.sub(r'^#{4,}\s*', '', text, flags=re.MULTILINE)
        
        # Remove backticks (code markers) but keep the content
        text = text.replace("`", "")
        
        # Keep ** for bold (will be rendered by frontend) - don't remove
        # Keep * for lists - don't remove
        
        # Clean up excessive blank lines (more than 2 consecutive)
        text = re.sub(r'\n{4,}', '\n\n\n', text)
        
        return text.strip()

    @property
    def _identifying_params(self) -> dict:
        return {
            "model": self.model_name,
            "api_url": self.api_url,
            "stream": USE_STREAM,
        }
