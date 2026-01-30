// frontend-react/src/components/documents/ConnectFolderModal.jsx

import React, { useState, useEffect, useRef } from "react";
import { createPortal } from "react-dom";
import { X, FolderOpen, AlertCircle, CheckCircle2, Loader2 } from "lucide-react";

const API_BASE = import.meta.env.VITE_API_URL || "http://localhost:8000";

export default function ConnectFolderModal({ isOpen, onClose, chatId, onConnected }) {
    const [files, setFiles] = useState([]);
    const [status, setStatus] = useState(null); // { type: "success" | "error" | "info", text: string }
    const [loading, setLoading] = useState(false);
    const [_, setDocumentsList] = useState([]); // Para mostrar resultados
    const [progressText, setProgressText] = useState("");
    const [hasSubmitted, setHasSubmitted] = useState(false);
    const addFiles = (e) => {
        e.stopPropagation();
        e.preventDefault();

        // Clear previous files
        setFiles([]);

        // if directory support is available
        if (e.dataTransfer && e.dataTransfer.items) {
            const items = e.dataTransfer.items;
            for (let i = 0; i < items.length; i++) {
                const item = items[i].webkitGetAsEntry();
                if (item) {
                    addDirectory(item);
                }
            }
            return;
        }

        // Fallback
        const files = e.target.files || e.dataTransfer.files;
        if (!files.length) {
            setStatus({ type: "error", text: "Tipo de archivo no aceptado" });
            return;
        }

        processFiles(files);
    };

    const addDirectory = (item) => {
        if (item.isDirectory) {
            const directoryReader = item.createReader();
            directoryReader.readEntries((entries) => {
                entries.forEach((entry) => {
                    addDirectory(entry);
                });
            });
        } else {
            item.file((file) => {
                processFiles([file]);
            });
        }
    };

    const processFiles = (files) => {
        const pdfFiles = Array.from(files).filter(file => file.name.toLowerCase().endsWith('.pdf'));
        setFiles(prev => [...prev, ...pdfFiles]);
    };
    useEffect(() => {
        if (!isOpen) {
            setFiles([]);
            setStatus(null);
            setLoading(false);
            setDocumentsList([]);
            setProgressText("");
            setHasSubmitted(false);
        }
    }, [isOpen]);

    if (!isOpen) return null;

    const handleFileChange = (e) => {
        const selectedFiles = Array.from(e.target.files).filter(file => file.name.toLowerCase().endsWith('.pdf'));
        setFiles(selectedFiles);
    };

    const handleSubmit = async (e) => {
        e.preventDefault();

        if (hasSubmitted) return;

        if (!chatId || files.length === 0) {
            setStatus({
                type: "error",
                text: "Debes seleccionar al menos un archivo PDF.",
            });
            return;
        }

        setHasSubmitted(true); 
        setLoading(true);
        setDocumentsList([]);
        setProgressText(`Procesando ${files.length} PDF(s)...`);

        try {
            const formData = new FormData();
            files.forEach(file => {
                formData.append("files", file);
            });

            const res = await fetch(`${API_BASE}/chats/${chatId}/documents/upload-folder`, {
                method: "POST",
                body: formData,
            });

            const data = await res.json();

            if (res.ok) {
                const uploadedDocs = data.documents.map(doc => ({
                    doc_id: doc.id,
                    filename: doc.filename,
                    status: "added",
                }));

                setDocumentsList(uploadedDocs);

                setStatus({
                    type: "success",
                    text: `Subida completada. ${data.successful} PDF(s) subidos exitosamente. ${data.failed} error(es).`,
                });
                if (onConnected) {
                    onConnected({ 
                        documents: uploadedDocs,
                        files_processed: data.successful,
                        total_files: data.total_files,
                        failed: data.failed
                    });
                }
            } else {
                setStatus({
                    type: "error",
                    text: data.detail || "Error al subir la carpeta",
                });
            }
        } catch (err) {
            setStatus({
                type: "error",
                text: `Error general: ${err.message}`,
            });
        } finally {
            setLoading(false);
            setProgressText("");
        }
    };

    const renderStatusIcon = () => {
        if (!status) return null;
        if (status.type === "success") return <CheckCircle2 size={16} />;
        if (status.type === "error") return <AlertCircle size={16} />;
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
                className="relative z-50 w-full max-w-xl max-h-[80vh] rounded-2xl shadow-2xl flex flex-col"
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
                            Carpeta de PDFs
                        </h2>
                        <p
                            className="text-xs mt-0.5"
                            style={{ color: "var(--text-soft)" }}
                        >
                            Se usará en este chat.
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
                    id="connect-folder-form"
                    className="flex-1 overflow-y-auto px-5 py-5" 
                    onSubmit={handleSubmit}
                >
                    {/* Dropzone */}
                    <div
                        className="rounded-2xl border border-dashed px-6 py-10 flex flex-col items-center text-center"
                        style={{
                            borderColor: "var(--border-soft)",
                            background: "var(--bg-main, #ffffff)", // todo blanco
                        }}
                        onDrop={addFiles}
                        onDragOver={(e) => {
                            e.preventDefault();
                            e.stopPropagation();
                        }}
                    >
                        <FolderOpen size={30} style={{ color: "var(--text-soft)" }} />

                        <p className="mt-3 text-sm" style={{ color: "var(--text-soft)" }}>
                            Búscala en tu equipo.
                        </p>

                        <button
                            type="button"
                            onClick={() => document.getElementById("folder-input").click()}
                            disabled={loading}
                            className="mt-5 px-5 py-2.5 rounded-xl text-sm font-semibold transition disabled:opacity-60 disabled:cursor-not-allowed"
                            style={{
                                background: "var(--accent)",
                                color: "#fff",
                            }}
                        >
                            Seleccionar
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

                        {files.length > 0 && (
                            <p className="mt-4 text-xs" style={{ color: "var(--text-soft)" }}>
                                {files.length} PDF(s) seleccionados.
                            </p>
                        )}
                    </div>

                    {/* Progreso / Estado */}
                    {(status || progressText) && (
                        <div className="mt-4 space-y-2">
                            {progressText && (
                                <div
                                    className="flex items-center gap-2 rounded-xl px-4 py-3 border"
                                    style={{
                                        borderColor: "var(--border-soft)",
                                        background: "var(--bg-soft, #f6f7fb)",
                                        color: "var(--text-soft)",
                                }}
                            >
                                <Loader2 className="animate-spin" size={16} />
                                <span className="text-sm">{progressText}</span>
                            </div>
                        )}

                        {status && (
                            <div
                                className="flex items-start gap-2 rounded-xl px-4 py-3 border"
                                style={{
                                    borderColor: "var(--border-soft)",
                                    background: "var(--bg-soft, #f6f7fb)",
                                    color: "var(--text-soft-strong)",
                                }}
                            >
                                {renderStatusIcon()}
                                <p className="text-sm leading-snug">{status.text}</p>
                            </div>
                        )}
                    </div>
                )}
            </form>

            {/* FOOTER */}
            <div className="px-5 py-4 border-t border-[var(--border-soft)] flex justify-end gap-2">
                <button
                    type="submit"
                    form="connect-folder-form"
                    disabled={hasSubmitted || loading || !chatId || files.length === 0}
                    className="px-5 py-2 rounded-xl text-sm font-semibold inline-flex items-center gap-2 transition disabled:opacity-60 disabled:cursor-not-allowed"
                    style={{
                        background: "var(--accent)",
                        color: "#fff",
                    }}
                >
                    {loading ? "Procesando..." : hasSubmitted ? "Conectado" : "Conectar"}
                </button>

            </div>
        </div>
    </div>,
    document.body
    );

}