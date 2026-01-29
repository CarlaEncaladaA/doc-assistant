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
- ✅ Ventanas de 2 páginas (stride 1) antes de chunkear (mejora recall en PDFs largos)
"""

import hashlib
import re
from pathlib import Path
from typing import List, Optional, Tuple, Dict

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
    - ✅ Windowing (2-page windows) for better retrieval across page boundaries
    - Extract and chunk text using RecursiveCharacterTextSplitter
    - Attach session-aware metadata
    - Generate deterministic document IDs from FILE BYTES
    """

    def __init__(self):
        # Recomendación para PDFs largos:
        # - CHUNK_SIZE 900–1200
        # - OVERLAP 120–200
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=settings.CHUNK_SIZE,
            chunk_overlap=settings.CHUNK_OVERLAP,
            separators=["\n\n", "\n", ". ", "; ", ": ", " ", ""],
            add_start_index=True,
        )

        # ✅ Ventana recomendada para tu arquitectura
        self.window_size = 2  # páginas por ventana
        self.window_stride = 1  # stride 1 = (1-2), (2-3), (3-4)...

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
        cleaned_pages: List[Document] = []
        raw_empty_like = 0

        for p in pages:
            raw_txt = (p.page_content or "")
            if len(raw_txt.strip()) < 5:
                raw_empty_like += 1

            txt = self._normalize_text(raw_txt)

            # No te quedes con páginas "vacías"
            if len(txt.strip()) < 5:
                continue

            meta = dict(p.metadata or {})
            cleaned_pages.append(Document(page_content=txt, metadata=meta))

        if not cleaned_pages:
            raise ValueError(
                f"No readable text after cleaning: {pdf_path}. "
                "Si el PDF es escaneado, necesitas OCR."
            )

        # Si demasiadas páginas son casi vacías, alerta (texto “normal” debería pasar esto)
        if raw_empty_like / max(1, len(pages)) > 0.6:
            raise ValueError(
                "El PDF parece tener poco texto extraíble (posible escaneo/sin OCR). "
                "Para estos PDFs necesitas OCR para poder buscar contenido."
            )

        # ------------------------------------------------------------
        # 2) Quitar encabezados/pies repetidos (heurística segura)
        # ------------------------------------------------------------
        cleaned_pages = self._strip_repeated_headers_footers(cleaned_pages)

        # ------------------------------------------------------------
        # 3) ✅ Ventanas de 2 páginas (stride 1) ANTES de chunkear
        #    Esto mejora recall cuando la información cruza el salto de página.
        # ------------------------------------------------------------
        window_docs: List[Document] = []
        n = len(cleaned_pages)
        ws = max(1, int(self.window_size))
        stride = max(1, int(self.window_stride))

        i = 0
        while i < n:
            win = cleaned_pages[i : i + ws]
            if not win:
                break

            merged_text = "\n\n".join(d.page_content for d in win if d.page_content)

            # páginas humanas 1-index basadas en el orden final (post-limpieza)
            page_start = i + 1
            page_end = min(i + len(win), n)

            meta = dict(win[0].metadata or {})
            meta.update({
                "page_start": page_start,
                "page_end": page_end,
            })

            window_docs.append(Document(page_content=merged_text, metadata=meta))
            i += stride

        if not window_docs:
            raise ValueError(f"No window docs constructed from PDF: {pdf_path}")

        # ------------------------------------------------------------
        # 4) Chunking sobre ventanas (no sobre páginas sueltas)
        # ------------------------------------------------------------
        chunks = self.text_splitter.split_documents(window_docs)

        if not chunks:
            raise ValueError(f"No text chunks extracted from PDF: {pdf_path}")

        filename = pdf_path.name  # luego tu VectorStoreManager lo reemplaza por el nombre original

        # ------------------------------------------------------------
        # 5) Metadata enriquecida por chunk
        # ------------------------------------------------------------
        for idx, chunk in enumerate(chunks):
            chunk.metadata = dict(chunk.metadata or {})

            # Traer page_start/end desde la ventana (más confiable que loader.page aquí)
            page_start = chunk.metadata.get("page_start", None)
            page_end = chunk.metadata.get("page_end", None)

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
        """Hash estable por bytes del archivo: rápido y consistente."""
        h = hashlib.sha256()
        with open(pdf_path, "rb") as f:
            for block in iter(lambda: f.read(1024 * 1024), b""):
                h.update(block)
        return h.hexdigest()

    def _normalize_text(self, text: str) -> str:
        """Normaliza espacios y saltos para mejorar embeddings + retrieval."""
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
        """
        if len(pages) < 8:
            return pages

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

            if 3 <= len(top) <= 80:
                top_counts[top] = top_counts.get(top, 0) + 1
            if 3 <= len(bottom) <= 80:
                bot_counts[bottom] = bot_counts.get(bottom, 0) + 1

        threshold = max(3, int(len(pages) * 0.35))
        repeated_top = {k for k, v in top_counts.items() if v >= threshold}
        repeated_bot = {k for k, v in bot_counts.items() if v >= threshold}

        if not repeated_top and not repeated_bot:
            return pages

        cleaned: List[Document] = []
        for p in pages:
            txt = p.page_content or ""
            lines = txt.splitlines()

            while lines and lines[0].strip() in repeated_top:
                lines.pop(0)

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