# src/core/document_processor.py
"""
Document processing service for PDF loading, text extraction, and chunking.
Supports session-aware metadata attachment for chat-scoped document QA.

MEJORAS (para PDFs largos):
- Hash determinístico por bytes del PDF (no por texto concatenado)
- Limpieza de espacios + normalización
- Reducción de ruido por encabezados/pies repetidos (heurística simple)
- Chunk metadata enriquecida: page_start/page_end + source
- Splitter con add_start_index para mejor trazabilidad
"""

import hashlib
import re
from pathlib import Path
from typing import List, Optional, Tuple, Dict

# Mantengo tus imports (compatibilidad)
from langchain.schema import Document
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_community.document_loaders import PyPDFLoader

from .config import settings


class DocumentProcessor:
    """
    Handles PDF document loading, text extraction, and chunking.

    Features:
    - Load PDFs using PyPDFLoader
    - Clean extracted text (normalize whitespace)
    - Optional heuristic removal of repeated headers/footers (helps long PDFs a LOT)
    - Extract and chunk text using RecursiveCharacterTextSplitter
    - Attach session-aware metadata
    - Generate deterministic document IDs from FILE BYTES
    """

    def __init__(self):
        # ⚠️ Recomendación práctica para PDFs largos:
        # - CHUNK_SIZE 900–1200
        # - OVERLAP 120–200
        # Si tus settings están muy bajos (<500), aumentan falsos positivos “random”.
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=settings.CHUNK_SIZE,
            chunk_overlap=settings.CHUNK_OVERLAP,
            separators=["\n\n", "\n", ". ", "; ", ": ", " ", ""],
            add_start_index=True,  # ✅ ayuda a rastrear
        )

    def process_pdf(
        self,
        pdf_path: Path,
        doc_id: Optional[str] = None,
        chat_session_id: Optional[str] = None,
    ) -> Tuple[str, List[Document]]:
        pdf_path = Path(pdf_path)

        if not pdf_path.exists():
            raise FileNotFoundError(f"PDF file not found: {pdf_path}")

        loader = PyPDFLoader(str(pdf_path))
        pages = loader.load()

        if not pages:
            raise ValueError(f"PDF file is empty or unreadable: {pdf_path}")

        # ✅ doc_id determinístico por bytes del archivo
        if not doc_id:
            content_hash = self._hash_file_bytes(pdf_path)
            doc_id = f"doc_{content_hash[:16]}"

        # ------------------------------------------------------------
        # 1) Limpieza base (espacios / saltos raros) por página
        # ------------------------------------------------------------
        cleaned_pages = []
        for p in pages:
            txt = p.page_content or ""
            txt = self._normalize_text(txt)
            # No te quedes con páginas "vacías"
            if len(txt.strip()) < 5:
                continue

            # preserva metadata del loader
            meta = dict(p.metadata or {})
            cleaned_pages.append(Document(page_content=txt, metadata=meta))

        if not cleaned_pages:
            raise ValueError(f"No readable text after cleaning: {pdf_path}")

        # ------------------------------------------------------------
        # 2) Quitar encabezados/pies repetidos (heurística segura)
        #    Esto reduce MUCHO el “random chunk” en PDFs largos.
        # ------------------------------------------------------------
        cleaned_pages = self._strip_repeated_headers_footers(cleaned_pages)

        # ------------------------------------------------------------
        # 3) Chunking
        # ------------------------------------------------------------
        chunks = self.text_splitter.split_documents(cleaned_pages)

        if not chunks:
            raise ValueError(f"No text chunks extracted from PDF: {pdf_path}")

        filename = pdf_path.name

        # ------------------------------------------------------------
        # 4) Metadata enriquecida por chunk
        # ------------------------------------------------------------
        for idx, chunk in enumerate(chunks):
            # intenta extraer página desde metadata original (PyPDFLoader suele poner "page")
            page_val = None
            try:
                page_val = (chunk.metadata or {}).get("page", None)
            except Exception:
                page_val = None

            # page_start / page_end: si no sabemos, guardamos al menos page si existe
            page_start = page_val
            page_end = page_val

            # LangChain suele usar "source" para trazabilidad
            chunk.metadata = dict(chunk.metadata or {})
            chunk.metadata.update({
                "document_id": doc_id,
                "filename": filename,
                "source": filename,
                "chunk_index": idx,
                "source_path": str(pdf_path),
                "page_start": page_start,
                "page_end": page_end,
            })

            if chat_session_id:
                chunk.metadata["chat_session_id"] = chat_session_id

        return doc_id, chunks

    # =========================
    # Helpers
    # =========================
    def _hash_file_bytes(self, pdf_path: Path) -> str:
        """
        Hash estable por bytes del archivo: rápido y consistente.
        """
        h = hashlib.sha256()
        with open(pdf_path, "rb") as f:
            for block in iter(lambda: f.read(1024 * 1024), b""):
                h.update(block)
        return h.hexdigest()

    def _normalize_text(self, text: str) -> str:
        """
        Normaliza espacios y saltos para mejorar embeddings + retrieval.
        """
        text = text.replace("\x00", " ")
        text = re.sub(r"[ \t]+", " ", text)
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()

    def _strip_repeated_headers_footers(self, pages: List[Document]) -> List[Document]:
        """
        Heurística simple:
        - Toma primeras y últimas líneas cortas de cada página
        - Si una misma línea aparece en muchas páginas, se considera header/footer
        - Se elimina de las páginas

        Esto ayuda mucho cuando el PDF tiene:
        "Universidad X", "Capítulo Y", "Página 32", etc.
        """
        if len(pages) < 8:
            # con pocos pages, no vale la pena tocar (reduce riesgo)
            return pages

        # recolectar candidatos
        top_counts: Dict[str, int] = {}
        bot_counts: Dict[str, int] = {}

        def pick_top(s: str) -> str:
            lines = [ln.strip() for ln in s.splitlines() if ln.strip()]
            return lines[0] if lines else ""

        def pick_bottom(s: str) -> str:
            lines = [ln.strip() for ln in s.splitlines() if ln.strip()]
            return lines[-1] if lines else ""

        for p in pages:
            txt = p.page_content or ""
            top = pick_top(txt)
            bottom = pick_bottom(txt)

            # solo líneas "cortas" para evitar borrar contenido real
            if 3 <= len(top) <= 80:
                top_counts[top] = top_counts.get(top, 0) + 1
            if 3 <= len(bottom) <= 80:
                bot_counts[bottom] = bot_counts.get(bottom, 0) + 1

        # umbral: aparece en >= 35% de páginas → repetido
        threshold = max(3, int(len(pages) * 0.35))
        repeated_top = {k for k, v in top_counts.items() if v >= threshold}
        repeated_bot = {k for k, v in bot_counts.items() if v >= threshold}

        if not repeated_top and not repeated_bot:
            return pages

        cleaned = []
        for p in pages:
            txt = p.page_content or ""
            lines = txt.splitlines()

            # quitar top repetido
            while lines and lines[0].strip() in repeated_top:
                lines.pop(0)

            # quitar bottom repetido
            while lines and lines[-1].strip() in repeated_bot:
                lines.pop()

            new_txt = "\n".join(lines).strip()
            if len(new_txt) < 5:
                continue

            cleaned.append(Document(page_content=new_txt, metadata=dict(p.metadata or {})))

        return cleaned if cleaned else pages

    def estimate_chunks(self, text: str) -> int:
        estimated = len(text) // settings.CHUNK_SIZE
        return max(1, estimated)