"""
Clean vector database and chat storage.
Removes all vector stores, chat data, and uploaded files.
"""
import shutil
from pathlib import Path
from src.core.config import settings

def clean_database():
    """Clean all data directories"""
    
    print("🧹 Limpiando base de datos y almacenamiento vectorial...")
    
    # Directories to clean
    dirs_to_clean = [
        settings.VECTOR_DB_DIR,
        settings.UPLOAD_DIR,
        settings.FAISS_DIR,
        settings.CACHE_DIR,
    ]
    
    for dir_path in dirs_to_clean:
        if dir_path.exists():
            try:
                shutil.rmtree(dir_path)
                print(f"✅ Eliminado: {dir_path}")
            except Exception as e:
                print(f"⚠️  Error eliminando {dir_path}: {e}")
        
        # Recreate directory
        dir_path.mkdir(parents=True, exist_ok=True)
        print(f"✅ Recreado: {dir_path}")
    
    # Clean chat storage (JSON)
    chat_file = settings.DATA_DIR / "chats.json"
    if chat_file.exists():
        try:
            chat_file.unlink()
            print(f"✅ Eliminado: {chat_file}")
        except Exception as e:
            print(f"⚠️  Error eliminando {chat_file}: {e}")
    
    print("\n✅ Base de datos limpiada exitosamente\n")

if __name__ == "__main__":
    clean_database()
