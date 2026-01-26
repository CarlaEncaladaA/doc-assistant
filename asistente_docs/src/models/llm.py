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
USE_STREAM = True   # Puedes poner True cuando quieras probar streaming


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
        # Check if prompt already contains RAG context
        # (RetrievalQA sends prompts with context already formatted)
        # ------------------------------------------------------
        has_rag_context = any(phrase in prompt.lower() for phrase in [
            "use the following", "context:", "pieces of context", 
            "based on the", "given the context"
        ])
        
        if has_rag_context:
            # Don't wrap - RetrievalQA already formatted it with context
            # Just add Spanish instruction at the beginning
            formatted_prompt = (
                "Responde SIEMPRE en español latino neutro. "
                "Da respuestas claras, bien estructuradas y concisas. "
                "No uses formato markdown. "
                "Usa SOLO la información del contexto proporcionado.\n\n"
                f"{prompt}"
            )
        else:
            # Direct user message without RAG context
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

                # Ollama stream devuelve NDJSON: una línea JSON por chunk
                for line in response.iter_lines():
                    if not line:
                        continue
                    try:
                        data = json.loads(line)
                    except Exception:
                        continue
                    if "response" in data:
                        full_text += data["response"]

                # limpieza básica de markdown
                for md_token in ["**", "*", "###", "##", "#", "`"]:
                    full_text = full_text.replace(md_token, "")

                return full_text.strip()

        except Exception as e:
            return f"❌ Error durante streaming: {str(e)}"

    # ======================================================================
    #  STREAMING GENERATOR (for real-time streaming)
    # ======================================================================
    def stream_response(self, prompt: str, stop: Optional[List[str]] = None) -> str:
        """
        Generator that yields response chunks in real-time.
        """
        if not getattr(settings, "LLM_ENABLED", True):
            yield "🟡 Ollama está desactivado. Puedo recuperar fragmentos, pero no generar respuesta."
            return
        
        # Same prompt formatting as _call
        has_rag_context = any(phrase in prompt.lower() for phrase in [
            "use the following", "context:", "pieces of context", 
            "based on the", "given the context"
        ])
        
        if has_rag_context:
            formatted_prompt = (
                "Responde SIEMPRE en español latino neutro. "
                "Da respuestas claras, bien estructuradas y concisas. "
                "No uses formato markdown. "
                "Usa SOLO la información del contexto proporcionado.\n\n"
                f"{prompt}"
            )
        else:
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
            "stream": True
        }

        timeout = httpx.Timeout(
            connect=settings.LLM_CONNECT_TIMEOUT,
            read=settings.LLM_TIMEOUT,
            write=settings.LLM_TIMEOUT,
            pool=settings.LLM_TIMEOUT,
        )

        try:
            with httpx.Client(timeout=timeout) as client:
                with client.stream(
                    "POST",
                    self.api_url,
                    json=payload,
                    headers={"Content-Type": "application/json"}
                ) as response:
                    response.raise_for_status()

                    for line in response.iter_lines():
                        if not line:
                            continue
                        try:
                            data = json.loads(line)
                        except Exception:
                            continue
                        if "response" in data:
                            text_chunk = data["response"]
                            # Basic markdown cleanup
                            for md_token in ["**", "*", "###", "##", "#", "`"]:
                                text_chunk = text_chunk.replace(md_token, "")
                            if text_chunk.strip():
                                yield text_chunk

        except Exception as e:
            yield f"❌ Error: {str(e)}"