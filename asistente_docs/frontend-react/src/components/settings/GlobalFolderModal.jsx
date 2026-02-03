// frontend-react/src/components/settings/GlobalFolderModal.jsx

import React, { useState, useEffect } from "react";
import { createPortal } from "react-dom";
import { X, FolderOpen, AlertCircle, CheckCircle2, Loader2 } from "lucide-react";

const API_BASE = import.meta.env.VITE_API_URL || "http://localhost:8000";

export default function GlobalFolderModal({ isOpen, onClose, onConfigured }) {
    const [folderPath, setFolderPath] = useState("");
    const [loading, setLoading] = useState(false);
    const [status, setStatus] = useState(null); // { type: "success" | "error" | "info", text: string }

    useEffect(() => {
        if (!isOpen) {
            setFolderPath("");
            setStatus(null);
            setLoading(false);
        }
    }, [isOpen]);

    if (!isOpen) return null;

    const handleSubmit = async (e) => {
        e.preventDefault();

        if (!folderPath.trim()) {
            setStatus({
                type: "error",
                text: "Debe ingresar una ruta de carpeta",
            });
            return;
        }

        setLoading(true);
        setStatus({ type: "info", text: "Indexando carpeta..." });

        try {
            const res = await fetch(`${API_BASE}/settings/global-folder`, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                },
                body: JSON.stringify({
                    folder_path: folderPath,
                    force_reindex: false,
                }),
            });

            const data = await res.json();

            if (res.ok) {
                const hasErrors = data.errors > 0;
                const statusType = data.total_documents === 0 ? "error" : (hasErrors ? "info" : "success");

                let message = `Carpeta configurada. ${data.total_documents} documentos indexados (${data.total_chunks} fragmentos). ${data.added} nuevos, ${data.skipped} ya existentes.`;

                if (hasErrors) {
                    message += ` ${data.errors} archivo(s) con errores.`;

                    // Mostrar detalles de errores
                    if (data.error_details && data.error_details.length > 0) {
                        const errorList = data.error_details.slice(0, 3).map(e => `\n- ${e.file}: ${e.error}`).join('');
                        message += errorList;
                        if (data.error_details.length > 3) {
                            message += `\n... y ${data.error_details.length - 3} más`;
                        }
                    }
                }

                if (data.total_documents === 0) {
                    message = "⚠️ No se pudo indexar ningún documento. " + message;
                }

                setStatus({
                    type: statusType,
                    text: message,
                });

                // Notify parent component
                if (onConfigured) {
                    onConfigured(data);
                }
            } else {
                setStatus({
                    type: "error",
                    text: data.detail || "Error al configurar carpeta global",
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
        if (status.type === "info") return <Loader2 className="animate-spin" size={16} />;
        return <AlertCircle size={16} />;
    };

    return createPortal(
        <div className="fixed inset-0 z-[9999] flex items-center justify-center">
            {/* BACKDROP */}
            <div
                className="absolute inset-0"
                style={{ background: "rgba(0,0,0,0.4)" }}
                onClick={() => {
                    if (!loading) onClose();
                }}
            />

            {/* PANEL */}
            <div
                className="relative z-50 w-full max-w-xl rounded-2xl shadow-2xl flex flex-col"
                style={{
                    background: "var(--bg-main, #ffffff)",
                    border: "1px solid var(--border-soft)",
                }}
                onMouseDown={(e) => e.stopPropagation()}
            >
                {/* HEADER */}
                <div className="relative flex items-center justify-center px-5 py-4 border-b border-[var(--border-soft)]">
                    <div className="text-center">
                        <h2
                            className="text-base font-semibold"
                            style={{ color: "var(--text-main)" }}
                        >
                            Configurar Carpeta Global
                        </h2>
                        <p
                            className="text-xs mt-0.5"
                            style={{ color: "var(--text-soft)" }}
                        >
                            Disponible para todos los chats sin archivos cargados
                        </p>
                    </div>

                    {/* Cerrar (X) */}
                    <button
                        type="button"
                        onClick={onClose}
                        disabled={loading}
                        className="absolute right-3 top-3 w-9 h-9 rounded-full flex items-center justify-center hover:bg-[var(--bg-soft)] transition disabled:opacity-60 disabled:cursor-not-allowed"
                        aria-label="Cerrar"
                    >
                        <X size={18} style={{ color: "var(--text-main)" }} />
                    </button>
                </div>

                {/* CONTENIDO */}
                <form
                    id="global-folder-form"
                    className="flex-1 px-5 py-5"
                    onSubmit={handleSubmit}
                >
                    {/* Icono */}
                    <div className="flex justify-center mb-4">
                        <FolderOpen size={40} style={{ color: "var(--text-soft)" }} />
                    </div>

                    {/* Input de ruta */}
                    <div className="mb-4">
                        <label
                            htmlFor="folder-path"
                            className="block text-sm font-medium mb-2"
                            style={{ color: "var(--text-main)" }}
                        >
                            Ruta absoluta de la carpeta
                        </label>
                        <input
                            id="folder-path"
                            type="text"
                            value={folderPath}
                            onChange={(e) => setFolderPath(e.target.value)}
                            placeholder="Ejemplo: C:\Users\Usuario\Documentos\PDFs"
                            disabled={loading}
                            className="w-full px-4 py-3 rounded-lg text-sm transition disabled:opacity-60 disabled:cursor-not-allowed"
                            style={{
                                background: "var(--bg-soft)",
                                border: "1px solid var(--border-soft)",
                                color: "var(--text-main)",
                            }}
                        />
                        <p className="mt-2 text-xs" style={{ color: "var(--text-soft)" }}>
                            La carpeta debe contener archivos PDF. Se indexarán de forma recursiva.
                        </p>
                    </div>

                    {/* Estado */}
                    {status && (
                        <div
                            className="flex items-start gap-2 rounded-xl px-4 py-3 border"
                            style={{
                                borderColor: "var(--border-soft)",
                                background: "var(--bg-soft, #f6f7fb)",
                                color: status.type === "error" ? "#e74c3c" : "var(--text-soft-strong)",
                            }}
                        >
                            {renderStatusIcon()}
                            <p className="text-sm leading-snug">{status.text}</p>
                        </div>
                    )}
                </form>

                {/* FOOTER */}
                <div className="px-5 py-4 border-t border-[var(--border-soft)] flex justify-end gap-2">
                    <button
                        type="button"
                        onClick={onClose}
                        disabled={loading}
                        className="px-5 py-2 rounded-xl text-sm font-semibold transition disabled:opacity-60 disabled:cursor-not-allowed"
                        style={{
                            background: "var(--bg-soft)",
                            color: "var(--text-main)",
                            border: "1px solid var(--border-soft)",
                        }}
                    >
                        Cancelar
                    </button>

                    <button
                        type="submit"
                        form="global-folder-form"
                        disabled={loading || !folderPath.trim()}
                        className="px-5 py-2 rounded-xl text-sm font-semibold inline-flex items-center gap-2 transition disabled:opacity-60 disabled:cursor-not-allowed"
                        style={{
                            background: "var(--accent)",
                            color: "#fff",
                        }}
                    >
                        {loading ? (
                            <>
                                <Loader2 className="animate-spin" size={16} />
                                Indexando...
                            </>
                        ) : (
                            "Configurar"
                        )}
                    </button>
                </div>
            </div>
        </div>,
        document.body
    );
}
