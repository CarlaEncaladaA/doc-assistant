import React, { useState, useEffect } from "react";
import { createPortal } from "react-dom";
import { X, FolderOpen, AlertCircle, CheckCircle2, Loader2 } from "lucide-react";

const API_BASE = import.meta.env.VITE_API_URL || "http://localhost:8000";

export default function ConnectFolderModal({ isOpen, onClose, chatId, onConnected }) {
    const [relativeFolder, setRelativeFolder] = useState("");
    const [collection, setCollection] = useState("");
    const [recursive, setRecursive] = useState(true);
    const [reindex, setReindex] = useState(false);
    const [status, setStatus] = useState(null); // { type: "success" | "error" | "info", text: string }
    const [loading, setLoading] = useState(false);
    const [documentsList, setDocumentsList] = useState([]); // Para mostrar resultados

    useEffect(() => {
        if (!isOpen) {
            setRelativeFolder("");
            setCollection("");
            setRecursive(true);
            setReindex(false);
            setStatus(null);
            setLoading(false);
            setDocumentsList([]);
        }
    }, [isOpen]);

    if (!isOpen) return null;

    const handleSubmit = async (e) => {
        e.preventDefault();
        if (!chatId || !relativeFolder.trim()) {
            setStatus({
                type: "error",
                text: "Debes especificar una ruta de carpeta relativa dentro de PDF_ROOT_DIR.",
            });
            return;
        }

        setLoading(true);
        setDocumentsList([]);
        setStatus({
            type: "info",
            text: "Conectando carpeta y indexando PDFs. Este proceso puede tardar unos minutos si hay muchos documentos.",
        });

        const requestBody = {
            chat_id: chatId,
            relative_folder: relativeFolder.trim(),
            collection: collection.trim() || null,
            recursive: recursive,
            reindex: reindex,
        };

        try {
            const res = await fetch(`${API_BASE}/documents/connect-folder`, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                },
                body: JSON.stringify(requestBody),
            });

            const data = await res.json();

            if (res.ok) {
                // Éxito total o parcial
                const totalProcessed = data.added + data.associated_existing;
                const errorCount = data.errors ? data.errors.length : 0;

                setStatus({
                    type: "success",
                    text:
                        totalProcessed > 0
                            ? `Carpeta conectada. ${data.added} PDF(s) nuevos indexados, ${data.associated_existing} asociados. ${errorCount} error(es).`
                            : `No se agregaron nuevos documentos. ${data.associated_existing} documentos asociados al chat.`,
                });

                if (data.documents && data.documents.length > 0) {
                    setDocumentsList(data.documents);
                }

                if (onConnected) {
                    onConnected(data);
                }

                // Limpiar formulario después de 2 segundos
                setTimeout(() => {
                    setRelativeFolder("");
                    setCollection("");
                }, 2000);
            } else {
                // Error
                setStatus({
                    type: "error",
                    text: data.detail || "No se pudo conectar la carpeta.",
                });
            }
        } catch (err) {
            setStatus({
                type: "error",
                text: `Error de conexión: ${err.message}`,
            });
        } finally {
            setLoading(false);
        }
    };

    const renderStatusIcon = () => {
        if (!status) return null;
        if (status.type === "success") return <CheckCircle2 size={16} />;
        if (status.type === "error") return <AlertCircle size={16} />;
        return <AlertCircle size={16} />;
    };

    return createPortal(
        <div
            className="
                fixed inset-0 z-[9999]
                flex items-center justify-center
                bg-black/40 backdrop-blur-sm
            "
        >
            {/* Modal */}
            <div
                className="
                    w-full max-w-lg rounded-2xl p-6
                    bg-[var(--bg-elevated)] text-[var(--text)]
                    shadow-2xl border border-[var(--border-soft)]
                "
            >
                {/* Header */}
                <div className="flex items-start justify-between gap-4">
                    <div>
                        <h2 className="text-lg font-semibold flex items-center gap-2">
                            <FolderOpen size={20} />
                            Conectar carpeta de PDFs
                        </h2>
                        <p className="mt-1 text-sm text-[var(--text-soft)]">
                            Conecta un repositorio grande (200–1000 PDFs) para hacer consultas
                            rápidas. El sistema seleccionará automáticamente los documentos más
                            relevantes en cada pregunta.
                        </p>
                    </div>

                    <button
                        type="button"
                        onClick={onClose}
                        className="
                            w-8 h-8 flex items-center justify-center rounded-full
                            hover:bg-[var(--bg-soft)] transition
                        "
                        disabled={loading}
                    >
                        <X size={16} />
                    </button>
                </div>

                {/* Body */}
                <form className="mt-4 space-y-4" onSubmit={handleSubmit}>
                    <div>
                        <label className="block text-sm font-medium mb-1">
                            Carpeta de PDFs
                        </label>
                        <div
                            className="
                                border border-dashed border-[var(--border-soft)]
                                rounded-xl p-4 flex flex-col items-center justify-center gap-2
                                bg-[var(--bg-soft)]
                            "
                        >
                            <FolderOpen size={32} />
                            <p className="text-sm text-[var(--text-soft)] text-center">
                                Selecciona una carpeta que contenga archivos PDF. El sistema
                                cargará automáticamente todos los PDFs encontrados.
                            </p>
                            <button
                                type="button"
                                onClick={() => document.getElementById('folder-input').click()}
                                className="px-4 py-2 bg-[var(--accent)] text-white rounded-lg text-sm hover:opacity-90 transition"
                                disabled={loading}
                            >
                                Seleccionar carpeta
                            </button>
                            <input
                                id="folder-input"
                                type="file"
                                multiple
                                directory="true"
                                webkitdirectory="true"
                                className="hidden"
                                onChange={handleFileChange}
                                disabled={loading}
                            />
                        </div>
                        {files.length > 0 && (
                            <p className="mt-2 text-xs text-[var(--text-soft)]">
                                {files.length} PDF(s) seleccionados.
                            </p>
                        )}
                    </div>

                    {/* Mensaje de estado / toast interno */}
                    {(status || progressText) && (
                        <div className="space-y-2 mt-2">
                            {status && (
                                <div
                                    className={`
                                        flex items-start gap-2 rounded-lg px-3 py-2 text-sm
                                        ${
                                            status.type === "success"
                                                ? "bg-emerald-500/10 text-emerald-400"
                                                : status.type === "error"
                                                ? "bg-red-500/10 text-red-400"
                                                : "bg-[var(--bg-soft)] text-[var(--text-soft)]"
                                        }
                                    `}
                                >
                                    {renderStatusIcon()}
                                    <p>{status.text}</p>
                                </div>
                            )}
                            {progressText && (
                                <div
                                    className="
                                        flex items-start gap-2 rounded-lg px-3 py-2 text-xs
                                        bg-[var(--bg-soft)] text-[var(--text-soft)]
                                    "
                                >
                                    <Loader2 className="animate-spin mt-0.5" size={14} />
                                    <p>{progressText}</p>
                                </div>
                            )}
                        </div>
                    )}

                    {/* Footer */}
                    <div className="mt-4 flex justify-end gap-2">
                        <button
                            type="button"
                            onClick={onClose}
                            className="
                                px-4 py-2 rounded-xl text-sm font-medium
                                bg-[var(--bg-soft)]
                                border border-[var(--border-soft)]
                            "
                            disabled={loading}
                        >
                            Cancelar
                        </button>
                        <button
                            type="submit"
                            disabled={loading || !chatId || files.length === 0}
                            className="
                                px-4 py-2 rounded-xl text-sm font-medium
                                bg-[var(--accent)]
                                text-white
                                disabled:opacity-60 disabled:cursor-not-allowed
                                inline-flex items-center gap-2
                            "
                        >
                            {loading && <Loader2 className="animate-spin" size={16} />}
                            {loading ? "Conectando carpeta..." : "Conectar carpeta"}
                        </button>
                    </div>
                </form>
            </div>
        </div>,
        document.body
    );
}