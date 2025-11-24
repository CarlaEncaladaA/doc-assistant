"""
Configuration settings for the Document Assistant
"""
import os
from pathlib import Path
from typing import Dict, Any

os.environ['TOKENIZERS_PARALLELISM'] = 'false'


class Settings:
    """Application settings and configuration"""

    # ====== REMOTE / LOCAL LLM API ======
    LOCAL_API_URL: str = "http://172.18.72.222:11500/api/generate"
    DEFAULT_MODEL: str = "gemma3:12b"

    # ====== SERVER ======
    API_HOST: str = "localhost"
    API_PORT: int = 8000
    WEB_SERVER_PORT: int = 3000

    # ====== PROJECT PATHS ======
    PROJECT_ROOT: Path = Path(__file__).parent.parent.parent

    # Nuevo alias para compatibilidad con FAISS avanzado
    DATA_DIR: Path = PROJECT_ROOT / "data"

    UPLOAD_DIR: Path = DATA_DIR / "uploads"
    VECTOR_DB_DIR: Path = DATA_DIR / "vector_dbs"
    CACHE_DIR: Path = DATA_DIR / "cache"
    FAISS_DIR: Path = DATA_DIR / "faiss"  # para índices por chat

    # ====== NLP / AI ======
    EMBEDDING_MODEL: str = "sentence-transformers/all-MiniLM-L6-v2"
    CHUNK_SIZE: int = 1200
    CHUNK_OVERLAP: int = 200

    LLM_TEMPERATURE: float = 0.1
    LLM_MAX_TOKENS: int = 500
    LLM_TIMEOUT: float = 300.0  # 5 minutos

    # ====== CHAT STORAGE ======
    CHAT_STORAGE: str = "json"   # luego se puede cambiar a "mongo"
    MONGO_URI: str = "mongodb://localhost:27017"
    MONGO_DB_NAME: str = "asistente_docs"
    MONGO_CHAT_COLLECTION: str = "chats"

    @classmethod
    def create_directories(cls) -> None:
        for dir_path in [cls.DATA_DIR, cls.UPLOAD_DIR,
                            cls.VECTOR_DB_DIR, cls.CACHE_DIR, cls.FAISS_DIR]:
            dir_path.mkdir(parents=True, exist_ok=True)

    @classmethod
    def get_settings_dict(cls) -> Dict[str, Any]:
        return {key: getattr(cls, key)
                for key in dir(cls)
                if not key.startswith('_') and not callable(getattr(cls, key))}


settings = Settings()
settings.create_directories()