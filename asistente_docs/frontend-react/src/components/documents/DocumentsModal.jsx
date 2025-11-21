import { X, FileText } from "lucide-react";

export default function DocumentsModal({ open, onClose, documents, onDelete }) {
    if (!open) return null;

    return (
        <div
            className="
                fixed inset-0 bg-black/40 backdrop-blur-sm
                flex justify-center items-center z-50 p-4
                animate-fadeIn
            "
        >
            <div
                className="
                    w-full max-w-md p-6 rounded-2xl shadow-2xl
                    animate-scaleIn
                "
                style={{
                    background: "var(--bg-soft)",
                    color: "var(--text)",
                    border: "1px solid var(--border-soft)",
                    boxShadow: "var(--shadow-soft)",
                }}
            >
                {/* HEADER */}
                <div className="flex justify-between items-center mb-4">
                    <h2 className="text-xl font-semibold flex items-center gap-2">
                        📁 Documentos cargados
                    </h2>

                    <button
                        onClick={onClose}
                        className="transition hover:opacity-80"
                        style={{ color: "var(--text-soft)" }}
                    >
                        <X size={22} />
                    </button>
                </div>

                {/* LISTA */}
                {documents.length === 0 ? (
                    <p className="text-sm" style={{ color: "var(--text-soft)" }}>
                        No se han cargado documentos en este chat.
                    </p>
                ) : (
                    <ul className="space-y-3">
                        {documents.map((doc) => (
                            <li
                                key={doc.id}
                                className="
                                    flex items-center justify-between gap-3
                                    rounded-xl p-3 animate-fadeIn
                                "
                                style={{
                                    background: "var(--bg)",
                                    border: "1px solid var(--border-soft)",
                                    boxShadow: "var(--shadow-soft)",
                                }}
                            >
                                {/* INFO DOCUMENTO */}
                                <div className="flex items-center gap-3">
                                    <FileText
                                        className="w-5 h-5"
                                        style={{ color: "var(--text)" }}
                                    />

                                    <div className="flex flex-col">
                                        <span className="font-medium">{doc.filename}</span>
                                        <span
                                            className="text-xs"
                                            style={{ color: "var(--text-soft)" }}
                                        >
                                            {doc.num_chunks} chunks — {doc.total_chars} chars
                                        </span>
                                    </div>
                                </div>

                                {/* BOTÓN ELIMINAR */}
                                <button
                                    onClick={() => onDelete(doc.id)}
                                    className="text-sm font-medium hover:opacity-80 transition"
                                    style={{ color: "#ef4444" }} // rojo moderno elegante
                                >
                                    Eliminar
                                </button>
                            </li>
                        ))}
                    </ul>
                )}
            </div>
        </div>
    );
}