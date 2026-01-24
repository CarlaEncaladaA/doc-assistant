# ✅ PÉGALA AQUÍ (antes de @router.post)
def build_answer_without_llm(question: str, docs, max_snippets: int = 2) -> str:
    if not docs:
        return "🟡 Ollama está desactivado y no se encontraron fragmentos relevantes en los documentos."

    lines = ["🟡 Ollama está desactivado. Te muestro fragmentos relevantes encontrados:"]
    for i, d in enumerate(docs[:max_snippets], start=1):
        text = (getattr(d, "page_content", "") or "").strip().replace("\n", " ")
        if len(text) > 300:
            text = text[:300].rstrip() + "…"
        lines.append(f"{i}) {text}")
    return "\n".join(lines)
