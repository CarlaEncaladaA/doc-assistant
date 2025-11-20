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
    try:
        payload = {
            "model": settings.DEFAULT_MODEL,
            "prompt": "Hola, prueba de conexión rápida en español.",
            "stream": False
        }

        # POST correcto a /api/generate
        response = requests.post(
            settings.LOCAL_API_URL,
            json=payload,
            timeout=180
        )

        if response.status_code == 200:
            print(f"✅ Modelo '{settings.DEFAULT_MODEL}' precargado correctamente.")
        else:
            print(f"⚠️ Ollama respondió con código {response.status_code}: {response.text[:200]}")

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