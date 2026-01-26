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
        }
    }, [isOpen]);

    if (!isOpen) return null;

    const handleFileChange = (e) => {
        const selectedFiles = Array.from(e.target.files).filter(file => file.name.toLowerCase().endsWith('.pdf'));
        setFiles(selectedFiles);
    };

    const handleSubmit = async (e) => {
        e.preventDefault();
        if (!chatId || files.length === 0) {
            setStatus({
                type: "error",
                text: "Debes seleccionar al menos un archivo PDF.",
            });
            return;
        }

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
                        <h2 className="flex items-center gap-2 text-lg font-semibold">
                            <FolderOpen size={20} />
                            Subir PDFs desde carpeta
                        </h2>
                        <p className="mt-1 text-sm text-[var(--text-soft)]">
                            Selecciona una carpeta para subir todos los PDFs encontrados.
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
                        <label className="block mb-1 text-sm font-medium">
                            Seleccionar carpeta
                        </label>
                        <div
                            className="
                                border border-dashed border-[var(--border-soft)]
                                rounded-xl p-4 flex flex-col items-center justify-center gap-2
                                bg-[var(--bg-soft)]
                            "
                            onDrop={addFiles}
                            onDragOver={(e) => { e.preventDefault(); e.stopPropagation(); }}
                        >
                            <FolderOpen size={32} />
                            <p className="text-sm text-[var(--text-soft)] text-center">
                                Arrastra y suelta una carpeta aquí o selecciona una carpeta para subir todos los PDFs encontrados.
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
                        <div className="mt-2 space-y-2">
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
                    <div className="flex justify-end gap-2 mt-4">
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
                            {loading ? "Subiendo PDFs..." : "Subir PDFs"}
                        </button>
                    </div>
                </form>
            </div>
        </div>,
        document.body
    );
}