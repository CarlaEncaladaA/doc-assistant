// src/components/documents/DocumentsModal.jsx
import { X, FileText, ExternalLink, Download } from "lucide-react";

/*const API_BASE = "http://localhost:8000";*/
const API_BASE = import.meta.env.VITE_API_URL || "http://localhost:8000";

function formatBytes(bytes) {
    if (!bytes || isNaN(bytes)) return "";
    if (bytes < 1024) return `${bytes} B`;
    const kb = bytes / 1024;
    if (kb < 1024) return `${kb.toFixed(1)} KB`;
    const mb = kb / 1024;
    if (mb < 1024) return `${mb.toFixed(1)} MB`;
    const gb = mb / 1024;
    return `${gb.toFixed(1)} GB`;
    }

    function formatDate(iso) {
    if (!iso) return "";
    try {
        const d = new Date(iso);
        return d.toLocaleString();
    } catch {
        return iso;
    }
    }

    export default function DocumentsModal({ open, onClose, documents = [] }) {
    if (!open) return null;

    const hasDocs = documents && documents.length > 0;

    return (
        <div className="fixed inset-0 z-40 flex items-center justify-center">
        {/* BACKDROP */}
        <div
            className="absolute inset-0"
            style={{
            background: "rgba(0,0,0,0.4)",
            }}
            onClick={onClose}
        />

        {/* PANEL */}
        <div
            className="relative z-50 w-full max-w-3xl max-h-[80vh] rounded-2xl shadow-2xl flex flex-col"
            style={{
            background: "var(--bg-main)",
            border: "1px solid var(--border-soft)",
            }}
        >
            {/* HEADER */}
            <div className="flex items-center justify-between px-5 py-3 border-b border-[var(--border-soft)]">
            <div>
                <h2
                className="text-base font-semibold"
                style={{ color: "var(--text-main)" }}
                >
                Documentos del chat
                </h2>
                <p
                className="text-xs mt-0.5"
                style={{ color: "var(--text-soft)" }}
                >
                PDFs asociados al chat actual. Estos documentos se usan como
                contexto para las respuestas.
                </p>
            </div>

            <button
                onClick={onClose}
                className="p-1.5 rounded-full hover:bg-[var(--bg-soft)] transition"
                aria-label="Cerrar"
            >
                <X size={16} style={{ color: "var(--text-soft)" }} />
            </button>
            </div>

            {/* CONTENIDO */}
            <div className="flex-1 overflow-y-auto px-5 py-4">
            {!hasDocs && (
                <div className="flex flex-col items-center justify-center text-center py-8">
                <div className="mb-3">
                    <FileText
                    size={28}
                    style={{ color: "var(--text-soft)" }}
                    />
                </div>
                <p
                    className="text-sm font-medium"
                    style={{ color: "var(--text-soft-strong)" }}
                >
                    No hay documentos asociados a este chat todavía.
                </p>
                <p
                    className="text-xs mt-1 max-w-sm"
                    style={{ color: "var(--text-soft)" }}
                >
                    Carga uno o varios PDFs desde el botón “+” en la barra inferior
                    del chat para comenzar a hacer consultas basadas en documentos.
                </p>
                </div>
            )}

            {hasDocs && (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                {documents.map((doc) => {
                    const id = doc.id || doc._id;
                    const filename =
                    doc.filename || doc.name || "Documento sin nombre";
                    const size =
                    doc.size_bytes || doc.size || doc.file_size || null;
                    const chunks =
                    doc.chunks ||
                    doc.num_chunks ||
                    doc.chunk_count ||
                    doc.total_chunks ||
                    null;
                    const createdAt =
                    doc.added_at ||
                    doc.created_at ||
                    doc.uploaded_at ||
                    doc.timestamp ||
                    null;

                    return (
                    <div
                        key={id || filename}
                        className="border rounded-xl px-3 py-3 flex gap-3 items-start"
                        style={{ borderColor: "var(--border-soft)" }}
                    >
                        <div className="mt-0.5">
                        <FileText
                            size={18}
                            style={{ color: "var(--accent)" }}
                        />
                        </div>

                        <div className="flex-1 min-w-0">
                        <div
                            className="text-sm font-semibold truncate"
                            style={{ color: "var(--text-main)" }}
                            title={filename}
                        >
                            {filename}
                        </div>

                        <div className="mt-1 text-[11px] space-y-0.5">
                            {size && (
                            <div
                                style={{ color: "var(--text-soft)" }}
                            >
                                Tamaño:{" "}
                                <span className="font-medium">
                                {formatBytes(size)}
                                </span>
                            </div>
                            )}

                            {chunks !== null && chunks !== undefined && (
                            <div
                                style={{ color: "var(--text-soft)" }}
                            >
                                Chunks:{" "}
                                <span className="font-medium">
                                {chunks}
                                </span>
                            </div>
                            )}

                            {createdAt && (
                            <div
                                style={{ color: "var(--text-soft)" }}
                            >
                                Cargado:{" "}
                                <span className="font-medium">
                                {formatDate(createdAt)}
                                </span>
                            </div>
                            )}
                        </div>
                        </div>

                        <div className="flex gap-1">
                            <button
                                onClick={() => window.open(`${API_BASE}/files/${id}`, '_blank')}
                                className="px-2 py-1 text-xs rounded border hover:bg-[var(--bg-soft)] transition"
                                style={{
                                    borderColor: "var(--border-soft)",
                                    color: "var(--text-main)",
                                }}
                                title="Abrir documento"
                            >
                                <ExternalLink size={14} />
                            </button>
                            <button
                                onClick={() => {
                                    const link = document.createElement('a');
                                    link.href = `${API_BASE}/files/${id}?download=true`;
                                    link.click();
                                }}
                                className="px-2 py-1 text-xs rounded border hover:bg-[var(--bg-soft)] transition"
                                style={{
                                    borderColor: "var(--border-soft)",
                                    color: "var(--text-main)",
                                }}
                                title="Descargar documento"
                            >
                                <Download size={14} />
                            </button>
                        </div>
                    </div>
                    );
                })}
                </div>
            )}
            </div>

            {/* FOOTER */}
            <div className="px-5 py-3 border-t border-[var(--border-soft)] flex justify-end">
            <button
                onClick={onClose}
                className="px-3 py-1.5 rounded-lg text-xs border"
                style={{
                borderColor: "var(--border-soft)",
                color: "var(--text-soft-strong)",
                }}
            >
                Cerrar
            </button>
            </div>
        </div>
        </div>
    );
}