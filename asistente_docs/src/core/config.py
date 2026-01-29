"""
Configuration settings for the Document Assistant
"""
import os
from pathlib import Path
from typing import Dict, Any

os.environ['TOKENIZERS_PARALLELISM'] = 'false'

# ✅ Cargar .env (opción recomendada)
try:
    from dotenv import load_dotenv
    PROJECT_ROOT = Path(__file__).parent.parent.parent
    load_dotenv(PROJECT_ROOT / ".env")  # carga variables del .env
except Exception:
    # Si no tienes python-dotenv instalado, no rompe el backend
    PROJECT_ROOT = Path(__file__).parent.parent.parent
    
    
class Settings:
    """Application settings and configuration"""

    # ====== REMOTE / LOCAL LLM API ======
    LOCAL_API_URL: str = "http://172.18.79.35:11500/api/generate"
    #DEFAULT_MODEL: str = "gemma3:12b"

    # ====== REMOTE / LOCAL LLM API ======
    LLM_ENABLED: bool = os.getenv("LLM_ENABLED", "1") == "1"
    LOCAL_API_URL: str = os.getenv("LOCAL_API_URL", "http://localhost:11434/api/generate")
    LLM_CONNECT_TIMEOUT: float = float(os.getenv("LLM_CONNECT_TIMEOUT", "160"))
    LLM_TIMEOUT: float = float(os.getenv("LLM_TIMEOUT", "60.0"))

    #DEFAULT_MODEL: str = os.getenv("DEFAULT_MODEL", "gemma3:12b")  # opcional
    DEFAULT_MODEL: str = os.getenv("DEFAULT_MODEL", "qwen2.5-coder:1.5b") 

    # ====== SERVER ======
    API_HOST: str = "localhost"
    API_PORT: int = 8000
    WEB_SERVER_PORT: int = 3000

    # ====== PROJECT PATHS ======
    #PROJECT_ROOT: Path = Path(__file__).parent.parent.parent

    # ====== PROJECT PATHS ======
    PROJECT_ROOT: Path = PROJECT_ROOT
    DATA_DIR: Path = PROJECT_ROOT / "data"
    UPLOAD_DIR: Path = DATA_DIR / "uploads"
    CACHE_DIR: Path = DATA_DIR / "cache"

    # Rutas de FAISS (compatibilidad + nuevo esquema por sesión)
    FAISS_ROOT: Path = DATA_DIR / "faiss_db"          # requerido por el prompt
    VECTOR_DB_DIR: Path = DATA_DIR / "vector_dbs"     # compatibilidad previa
    FAISS_DIR: Path = DATA_DIR / "faiss"              # índices antiguos por chat

    # ====== NLP / AI ======
    EMBEDDING_MODEL: str = "sentence-transformers/all-MiniLM-L6-v2"
    CHUNK_SIZE: int = 1000  # ~1000 caracteres como pide el prompt
    CHUNK_OVERLAP: int = 150   # ya no usamos overlap al chunkear manualmente
    LLM_TEMPERATURE: float = 0.1
    LLM_MAX_TOKENS: int = 500
    #LLM_TIMEOUT: float = 300.0  # 5 minutos

    # ====== CHAT STORAGE ======
    CHAT_STORAGE: str = "mongo" 
    MONGO_URI: str = os.getenv("MONGO_URI", "mongodb://localhost:27017")
    MONGO_DB_NAME: str = os.getenv("MONGO_DB_NAME", "asistente_docs")
    MONGO_CHAT_COLLECTION: str = os.getenv("MONGO_CHAT_COLLECTION", "chats")
    
    # ======================================================
    # LÍMITES PARA COLECCIONES Y CARPETAS
    # ======================================================
    MAX_PDFS_PER_CHAT = 50
    FOLDER_TOP_DOCS = 20
    FOLDER_TOP_CHUNKS = 40
    #MAX_PDFS_PER_CHAT: int = 10
    #MAX_CHUNKS_PER_CHAT: int = 10_000
    #MAX_PDFS_PER_FOLDER: int = 80
    #FOLDER_TOP_DOCS: int = 10      # n.º máx. de documentos candidatos por consulta
    #FOLDER_TOP_CHUNKS: int = 20    # n.º de chunks máx. para el LLM
    
    
    # ======================================================
    # FOLDER INGESTION - SECURE PATH CONFIG
    # ======================================================
    PDF_ROOT_DIR: Path = Path(os.getenv("PDF_ROOT_DIR", str(PROJECT_ROOT / "data" / "pdf_library")))
    DOCUMENTS_REGISTRY_PATH: Path = DATA_DIR / "documents_registry.json"

    # ======================================================
    # SESIONES
    # ======================================================
    DEFAULT_SESSION_ID: str = "default"
    SESSION_COOKIE_NAME: str = "session_id"
    SESSION_MAX_AGE_HOURS: int = 24

    @classmethod
    def create_directories(cls) -> None:
        for dir_path in [
            cls.DATA_DIR,
            cls.UPLOAD_DIR,
            cls.CACHE_DIR,
            cls.FAISS_ROOT,
            cls.VECTOR_DB_DIR,
            cls.FAISS_DIR,
        ]:
            dir_path.mkdir(parents=True, exist_ok=True)

    @classmethod
    def get_settings_dict(cls) -> Dict[str, Any]:
        return {key: getattr(cls, key)
                for key in dir(cls)
                if not key.startswith('_') and not callable(getattr(cls, key))}


settings = Settings()
settings.create_directories()