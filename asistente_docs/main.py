#!/usr/bin/env python3
"""
Document Assistant - Main Entry Point
Fast startup script for the Document Assistant API server
"""

import uvicorn
import requests
from src.api import create_app
from src.core.config import settings


def warmup_ollama():
    """Precargar el modelo de Ollama al iniciar el servidor"""
    print("\n🧠 Precargando modelo en Ollama...")

    # ✅ 1) Si LLM está desactivado, NO intentar conexión
    if not getattr(settings, "LLM_ENABLED", True):
        print("🟡 LLM desactivado (LLM_ENABLED=0). Se omite la precarga de Ollama.")
        return

    try:
        payload = {
            "model": settings.DEFAULT_MODEL,
            "prompt": "Hola, prueba de conexión rápida en español.",
            "stream": False
        }

        # ✅ 2) Timeout más corto para no colgar el arranque
        response = requests.post(
            settings.LOCAL_API_URL,
            json=payload,
            timeout=getattr(settings, "LLM_CONNECT_TIMEOUT", 2)  # o usa 5 si prefieres
            #timeout=180
        )

        if response.status_code == 200:
            print(f"✅ Modelo '{settings.DEFAULT_MODEL}' precargado correctamente.")
        elif response.status_code == 404:
            print(f"⚠️ Modelo '{settings.DEFAULT_MODEL}' no existe en Ollama: {response.text[:200]}")
            print("👉 Si vas a usar Ollama local: ejecuta `ollama pull <modelo>` o cambia DEFAULT_MODEL.")
        else:
            print(f"⚠️ Ollama respondió con código {response.status_code}: {response.text[:200]}")

    except requests.exceptions.ConnectTimeout:
        print(f"⚠️ Timeout conectando a Ollama en {settings.LOCAL_API_URL}")
    except requests.exceptions.ConnectionError as e:
        print(f"⚠️ No se pudo conectar a Ollama en {settings.LOCAL_API_URL}: {e}")
    except Exception as e:
        print(f"❌ Error al precargar el modelo: {e}")

def main():
    print("Iniciando Asistente de Documentos...")
    print(f"API disponible en: http://{settings.API_HOST}:{settings.API_PORT}")
    print(f"Documentación en: http://{settings.API_HOST}:{settings.API_PORT}/docs\n")

    warmup_ollama()

    app = create_app()

    uvicorn.run(
        app,
        host=settings.API_HOST,
        port=settings.API_PORT,
        reload=False,
        log_level="info"
    )

if __name__ == "__main__":
    main()