#!/usr/bin/env python3
"""
Quick diagnostic script to check system status and configuration.
"""
import sys
from pathlib import Path

def check_environment():
    """Check environment setup"""
    print("\n📋 VERIFICACIÓN DE AMBIENTE\n")
    
    checks = {
        "Python version": lambda: f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
        "Proyecto directorio": lambda: str(Path.cwd()),
    }
    
    for check_name, check_fn in checks.items():
        try:
            result = check_fn()
            print(f"✅ {check_name}: {result}")
        except Exception as e:
            print(f"❌ {check_name}: {e}")

def check_dependencies():
    """Check required Python packages"""
    print("\n📦 VERIFICACIÓN DE DEPENDENCIAS\n")
    
    required_packages = [
        ("fastapi", "FastAPI"),
        ("uvicorn", "Uvicorn"),
        ("langchain", "LangChain"),
        ("faiss", "FAISS"),
        ("sentence_transformers", "Sentence Transformers"),
        ("pydantic", "Pydantic"),
        ("httpx", "HTTPX"),
        ("pymongo", "PyMongo"),
    ]
    
    for import_name, display_name in required_packages:
        try:
            __import__(import_name)
            print(f"✅ {display_name}")
        except ImportError:
            print(f"❌ {display_name} - NO INSTALADO")

def check_directories():
    """Check required directories"""
    print("\n📁 VERIFICACIÓN DE DIRECTORIOS\n")
    
    from src.core.config import settings
    
    directories = {
        "DATA_DIR": settings.DATA_DIR,
        "UPLOAD_DIR": settings.UPLOAD_DIR,
        "VECTOR_DB_DIR": settings.VECTOR_DB_DIR,
        "FAISS_DIR": settings.FAISS_DIR,
        "CACHE_DIR": settings.CACHE_DIR,
    }
    
    for dir_name, dir_path in directories.items():
        exists = dir_path.exists()
        status = "✅" if exists else "❌"
        print(f"{status} {dir_name}: {dir_path}")
        
        if exists:
            # Check files in directory
            files = list(dir_path.glob("*"))
            if files:
                print(f"   └─ Contiene {len(files)} archivo(s)")

def check_storage():
    """Check storage backend"""
    print("\n💾 VERIFICACIÓN DE ALMACENAMIENTO\n")
    
    from src.core.config import settings
    
    print(f"Backend de chats: {settings.CHAT_STORAGE}")
    
    if settings.CHAT_STORAGE == "json":
        chat_file = settings.DATA_DIR / "chats.json"
        if chat_file.exists():
            import json
            try:
                with open(chat_file) as f:
                    data = json.load(f)
                print(f"✅ Archivo de chats existe")
                print(f"   └─ Chats almacenados: {len(data)}")
            except Exception as e:
                print(f"⚠️  Error leyendo chats.json: {e}")
        else:
            print(f"⚠️  archivo de chats no existe (se creará al primer chat)")
    elif settings.CHAT_STORAGE == "mongo":
        print(f"MongoDB URI: {settings.MONGO_URI}")
        print(f"Base de datos: {settings.MONGO_DB_NAME}")

def check_llm():
    """Check LLM configuration"""
    print("\n🤖 VERIFICACIÓN DE LLM\n")
    
    from src.core.config import settings
    
    print(f"LLM Habilitado: {settings.LLM_ENABLED}")
    print(f"API URL: {settings.LOCAL_API_URL}")
    print(f"Modelo: {settings.DEFAULT_MODEL}")
    print(f"Temperatura: {settings.LLM_TEMPERATURE}")
    print(f"Max tokens: {settings.LLM_MAX_TOKENS}")
    
    if settings.LLM_ENABLED:
        import httpx
        try:
            with httpx.Client(timeout=2.0) as client:
                # Try to connect to Ollama
                response = client.get(f"{settings.LOCAL_API_URL.replace('/api/generate', '')}/api/tags")
                if response.status_code == 200:
                    print(f"\n✅ Ollama disponible")
                else:
                    print(f"\n❌ Ollama no responde (HTTP {response.status_code})")
        except Exception as e:
            print(f"\n❌ No se puede conectar a Ollama: {e}")

def main():
    print("\n" + "="*60)
    print("      DIAGNÓSTICO DEL ASISTENTE DE DOCUMENTOS")
    print("="*60)
    
    try:
        check_environment()
        check_dependencies()
        check_directories()
        check_storage()
        check_llm()
        
        print("\n" + "="*60)
        print("          DIAGNÓSTICO COMPLETADO")
        print("="*60 + "\n")
        
    except Exception as e:
        print(f"\n❌ Error durante diagnóstico: {e}\n")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
