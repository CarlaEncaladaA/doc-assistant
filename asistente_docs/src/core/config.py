"""
Configuration settings for the Document Assistant
"""
import os
from pathlib import Path
from typing import Dict, Any

os.environ["TOKENIZERS_PARALLELISM"] = "false"

# ✅ Cargar .env (opción recomendada)
try:
    from dotenv import load_dotenv
    PROJECT_ROOT = Path(__file__).parent.parent.parent
    load_dotenv(PROJECT_ROOT / ".env")
except Exception:
    PROJECT_ROOT = Path(__file__).parent.parent.parent


def _env_bool(name: str, default: bool) -> bool:
    v = os.getenv(name)
    if v is None:
        return default
    return v.strip().lower() in ("1", "true", "yes", "y", "on")


def _env_int(name: str, default: int) -> int:
    v = os.getenv(name)
    try:
        return int(v) if v is not None else default
    except Exception:
        return default


def _env_float(name: str, default: float) -> float:
    v = os.getenv(name)
    try:
        return float(v) if v is not None else default
    except Exception:
        return default


class Settings:
    """Application settings and configuration"""

    # ====== REMOTE / LOCAL LLM API ======
    LLM_ENABLED: bool = _env_bool("LLM_ENABLED", True)
    LOCAL_API_URL: str = os.getenv("LOCAL_API_URL", "http://localhost:11434/api/generate")

    # Timeouts: mejores defaults para RAG con prompts grandes
    LLM_CONNECT_TIMEOUT: float = _env_float("LLM_CONNECT_TIMEOUT", 60.0)
    LLM_TIMEOUT: float = _env_float("LLM_TIMEOUT", 180.0)

    DEFAULT_MODEL: str = os.getenv("DEFAULT_MODEL", "gemma3:4b")

    # Control streaming desde .env
    LLM_STREAM: bool = _env_bool("LLM_STREAM", True)

    # ====== SERVER ======
    API_HOST: str = "localhost"
    API_PORT: int = 8000
    WEB_SERVER_PORT: int = 3000

    # ====== PROJECT PATHS ======
    PROJECT_ROOT: Path = PROJECT_ROOT
    DATA_DIR: Path = PROJECT_ROOT / "data"
    UPLOAD_DIR: Path = DATA_DIR / "uploads"
    CACHE_DIR: Path = DATA_DIR / "cache"

    # Rutas de FAISS (compatibilidad + nuevo esquema por sesión)
    FAISS_ROOT: Path = DATA_DIR / "faiss_db"
    VECTOR_DB_DIR: Path = DATA_DIR / "vector_dbs"
    FAISS_DIR: Path = DATA_DIR / "faiss"

    # ====== NLP / AI ======
    EMBEDDING_MODEL: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    CHUNK_SIZE: int = _env_int("CHUNK_SIZE", 1000)
    CHUNK_OVERLAP: int = _env_int("CHUNK_OVERLAP", 150)

    # LLM params desde .env (antes estaban hardcodeados)
    LLM_TEMPERATURE: float = _env_float("LLM_TEMPERATURE", 0.1)
    LLM_MAX_TOKENS: int = _env_int("LLM_MAX_TOKENS", 800)

    # Opciones anti-alucinación (Ollama options)
    OLLAMA_TOP_P: float = _env_float("OLLAMA_TOP_P", 0.9)
    OLLAMA_TOP_K: int = _env_int("OLLAMA_TOP_K", 40)
    OLLAMA_REPEAT_PENALTY: float = _env_float("OLLAMA_REPEAT_PENALTY", 1.1)

    # ====== CHAT STORAGE ======
    CHAT_STORAGE: str = "mongo"
    MONGO_URI: str = os.getenv("MONGO_URI", "mongodb://localhost:27017")
    MONGO_DB_NAME: str = os.getenv("MONGO_DB_NAME", "asistente_docs")
    MONGO_CHAT_COLLECTION: str = os.getenv("MONGO_CHAT_COLLECTION", "chats")

    # ======================================================
    # LÍMITES PARA COLECCIONES Y CARPETAS
    # ======================================================
    MAX_PDFS_PER_CHAT = _env_int("MAX_PDFS_PER_CHAT", 50)
    FOLDER_TOP_DOCS = _env_int("FOLDER_TOP_DOCS", 20)
    FOLDER_TOP_CHUNKS = _env_int("FOLDER_TOP_CHUNKS", 40)

    # ======================================================
    # FOLDER INGESTION - SECURE PATH CONFIG
    # ======================================================
    PDF_ROOT_DIR: Path = Path(os.getenv("PDF_ROOT_DIR", str(PROJECT_ROOT / "data" / "pdf_library")))
    DOCUMENTS_REGISTRY_PATH: Path = DATA_DIR / "documents_registry.json"

    # ======================================================
    # CARPETA GLOBAL
    # ======================================================
    GLOBAL_FOLDER_ENABLED: bool = _env_bool("GLOBAL_FOLDER_ENABLED", True)
    GLOBAL_FOLDER_MAX_DOCS: int = _env_int("GLOBAL_FOLDER_MAX_DOCS", 200)
    GLOBAL_FOLDER_CONFIG_PATH: Path = DATA_DIR / "global_folder_config.json"

    # ======================================================
    # SESIONES
    # ======================================================
    DEFAULT_SESSION_ID: str = "default"
    SESSION_COOKIE_NAME: str = "session_id"
    SESSION_MAX_AGE_HOURS: int = 24

    VECTOR_CACHE_SIZE: int = 100        # Máximo de vector stores en cache
    VECTOR_CACHE_TTL: int = 1800        # TTL del cache en segundos (30 min)
    
    # Workers para paralelización
    MAX_PDF_WORKERS: int = 3            # PDFs procesados en paralelo
    MAX_RETRIEVER_WORKERS: int = 4      # Threads para cargar vector stores
    
    # Ya existentes (verificar que estén presentes)
    #FOLDER_TOP_DOCS: int = 10           # Ya deberías tenerlo
    #FOLDER_TOP_CHUNKS: int = 20         # Ya deberías tenerlo
    UPLOAD_DIR: Path = Path("./uploads")  # Ya deberías tenerlo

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
        return {
            key: getattr(cls, key)
            for key in dir(cls)
            if not key.startswith("_") and not callable(getattr(cls, key))
        }


settings = Settings()
settings.create_directories()