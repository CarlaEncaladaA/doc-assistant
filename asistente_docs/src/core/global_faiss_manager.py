from pathlib import Path
from typing import Optional, List

from langchain_community.vectorstores import FAISS
from langchain_community.embeddings import HuggingFaceEmbeddings

from .config import settings


class GlobalFaissManager:
    """
    FAISS Global para consultas rápidas cuando hay muchos PDFs.
    - Se cachea en RAM.
    - Se guarda en /data/vector_dbs/global
    """

    def __init__(self):
        self.global_path = Path(settings.VECTOR_DB_DIR) / "global"
        self.global_path.mkdir(parents=True, exist_ok=True)
        self._cache: Optional[FAISS] = None

    # ----------------------------------------------------------
    def _get_embeddings(self):
        return HuggingFaceEmbeddings(
            model_name=settings.EMBEDDING_MODEL,
            model_kwargs={"device": "cpu"},
            encode_kwargs={"normalize_embeddings": True},
        )

    # ----------------------------------------------------------
    def load(self) -> Optional[FAISS]:
        """Carga desde RAM o disco"""
        if self._cache is not None:
            return self._cache

        if not self.global_path.exists():
            return None

        try:
            embeddings = self._get_embeddings()
            store = FAISS.load_local(
                str(self.global_path),
                embeddings,
                allow_dangerous_deserialization=True
            )
            self._cache = store
            return store
        except:
            return None

    # ----------------------------------------------------------
    def save(self, store: FAISS):
        store.save_local(str(self.global_path))
        self._cache = store

    # ----------------------------------------------------------
    def rebuild_from_docs(self, doc_stores: List[FAISS]) -> Optional[FAISS]:
        """Reconstruir FAISS Global utilizando FAISS por documento."""
        if not doc_stores:
            return None

        base = doc_stores[0]
        for s in doc_stores[1:]:
            base.merge_from(s)

        self.save(base)
        return base