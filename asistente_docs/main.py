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
            "messages": [
                {"role": "user", "content": "Hola, prueba de conexión rápida."}
            ],
            "stream": False,
        }
        response = requests.post(
            settings.LOCAL_API_URL, json=payload, timeout=180
        )
        if response.status_code == 200:
            print(f"✅ Modelo '{settings.DEFAULT_MODEL}' precargado correctamente.")
        else:
            print(f"⚠️ Ollama respondió con código {response.status_code}: {response.text[:200]}")
    except Exception as e:
        print(f"❌ Error al precargar el modelo: {e}")
        
        
def main():
    """Main entry point for the application"""
    print("Iniciando Asistente de Documentos...")
    print(f"API disponible en: http://{settings.API_HOST}:{settings.API_PORT}")
    print(f"Documentación en: http://{settings.API_HOST}:{settings.API_PORT}/docs")
    print()

    # Precargar modelo Ollama
    warmup_ollama()
    
    # Create and run the FastAPI app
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