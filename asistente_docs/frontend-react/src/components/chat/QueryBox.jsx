import { useState } from "react";
import { Plus, Send, FileText, FolderOpen } from "lucide-react";
import UploadDocument from "../documents/UploadDocument";
import ModalPDF from "../documents/ModalPDF";
import ConnectFolderModal from "../documents/ConnectFolderModal";

const API_BASE = import.meta.env.VITE_API_URL;

export default function QueryBox({ onSend, chatId, disabled, onDocumentsUpdated }) {
    const [question, setQuestion] = useState("");
    const [showMenu, setShowMenu] = useState(false);
    const [showUpload, setShowUpload] = useState(false);
    const [showFolderModal, setShowFolderModal] = useState(false);
    const [loading, setLoading] = useState(false);

    const canInteract = !loading && !disabled && !!chatId;

    // =============================
    //   ENVIAR MENSAJE NORMAL
    // =============================
    const send = async (e) => {
        e?.preventDefault();
        const trimmed = question.trim();
        if (!trimmed || !chatId) return;

        if (!API_BASE) {
            console.error("VITE_API_URL no está configurada");
            onSend({
                type: "error",
                text: "La API no está configurada (VITE_API_URL). Revisa el .env del frontend.",
            });
            return;
        }

        onSend({ type: "user", text: trimmed });

        setQuestion("");
        setLoading(true);

        try {
            const res = await fetch(`${API_BASE}/chats/${chatId}/query`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ question: trimmed, doc_ids: [] }),
            });

            let data = {};
            try {
                data = await res.json();
            } catch (err) {
                console.error("Error parseando JSON de /chats/{id}/query:", err);
                // dejamos data = {}, pero no rompemos nada
            }

            if (res.ok) {
                onSend({ type: "ai", text: data.answer || "Sin respuesta generada." });
            } else {
                onSend({
                    type: "error",
                    text:
                        data.detail ||
                        data.error ||
                        `Error al procesar la consulta (HTTP ${res.status}).`,
                });
            }
        } catch (err) {
            console.error("Error en fetch /chats/{id}/query:", err);
            onSend({ type: "error", text: "No se pudo conectar al servidor." });
        } finally {
            setLoading(false);
        }
    };

    // =============================
    //   SUBIR PDF REAL
    // =============================
    const uploadPDF = async (file) => {
        if (!file || !chatId) return;

        if (!API_BASE) {
            console.error("VITE_API_URL no está configurada");
            onSend({
                type: "error",
                text: "No se puede subir el PDF porque la API no está configurada.",
            });
            return;
        }

        onSend({ type: "document", text: file.name });

        const formData = new FormData();
        formData.append("file", file);
        setLoading(true);

        try {
            const res = await fetch(`${API_BASE}/chats/${chatId}/upload`, {
                method: "POST",
                body: formData,
            });

            let data = {};
            try {
                data = await res.json();
            } catch (err) {
                console.error("Error parseando JSON de /chats/{id}/upload:", err);
            }

            if (res.ok) {
                onSend({
                    type: "ai",
                    text: `Documento "${file.name}" cargado y asociado al chat.`,
                });
                if (onDocumentsUpdated) onDocumentsUpdated();
            } else {
                onSend({
                    type: "error",
                    text:
                        data.detail ||
                        data.error ||
                        `Error al subir PDF (HTTP ${res.status}).`,
                });
            }
        } catch (err) {
            console.error("Error en fetch /chats/{id}/upload:", err);
            onSend({ type: "error", text: "No se pudo conectar al servidor." });
        } finally {
            setLoading(false);
            setShowUpload(false);
            setShowMenu(false);
        }
    };

    // =============================
    //   OPCIÓN: Conectar carpeta
    // =============================
    const connectFolder = () => {
        setShowFolderModal(true);
        setShowMenu(false);
    };

    return (
        <>
        <form
            onSubmit={send}
            className="
            w-full flex items-center gap-3 px-4 py-3 rounded-full
            shadow-xl backdrop-blur-lg relative
            "
            style={{
            background: "var(--bg-soft)",
            color: "var(--text)",
            border: "1px solid var(--border-soft)",
            boxShadow: "var(--shadow-soft)",
            }}
        >
            {/* BOTÓN + */}
            <div className="relative">
            <button
                type="button"
                onClick={() => canInteract && setShowMenu((v) => !v)}
                disabled={!canInteract}
                className="
                w-8 h-8 flex items-center justify-center rounded-full
                transition disabled:opacity-50 disabled:cursor-not-allowed
                "
                style={{
                background: "var(--input-bg)",
                border: "1px solid var(--border-soft)",
                }}
            >
                <Plus size={18} />
            </button>

            {/* MENÚ */}
            {showMenu && (
                <div
                className="absolute bottom-12 left-0 w-56 rounded-xl shadow-xl p-2 z-50"
                style={{
                    background: "var(--bg-soft)",
                    border: "1px solid var(--border-soft)",
                }}
                >
                <button
                    type="button"
                    onClick={() => setShowUpload(true)}
                    className="w-full flex items-center gap-2 px-3 py-2 rounded-lg transition text-sm hover:opacity-80"
                >
                    <FileText size={16} />
                    Cargar PDF
                </button>

                <button
                    type="button"
                    onClick={connectFolder}
                    className="w-full flex items-center gap-2 px-3 py-2 rounded-lg transition text-sm hover:opacity-80"
                >
                    <FolderOpen size={16} />
                    Conectar carpeta
                </button>
                </div>
            )}
            </div>

            {/* INPUT */}
            <input
            type="text"
            className="flex-1 bg-transparent outline-none placeholder-[var(--text-soft)]"
            placeholder={
                disabled
                ? "Inicializando chat..."
                : loading
                ? "Procesando..."
                : "Escribe tu mensaje aquí..."
            }
            disabled={!canInteract}
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            />

            {/* ENVIAR */}
            <button
            type="submit"
            disabled={!question.trim() || !canInteract}
            className="
                w-10 h-10 flex items-center justify-center rounded-full
                transition active:scale-95 disabled:opacity-50 disabled:cursor-not-allowed
            "
            style={{
                background: "var(--input-bg)",
                border: "1px solid var(--border-soft)",
            }}
            >
            <Send size={16} />
            </button>
        </form>

        {/* MODAL PDF */}
        <ModalPDF open={showUpload} onClose={() => setShowUpload(false)}>
            <h2 className="text-xl font-semibold mb-4 flex items-center gap-2">
            Cargar PDF
            </h2>
            <UploadDocument onUploaded={uploadPDF} />

            {loading && (
            <div className="mt-4 flex items-center gap-3 text-sm text-[var(--text-soft)]">
                <div className="w-4 h-4 border-2 border-blue-500 border-t-transparent rounded-full animate-spin"></div>
                Procesando documento...
            </div>
            )}
        </ModalPDF>

        {/* MODAL NUEVO — conectar carpeta */}
        <ConnectFolderModal
            isOpen={showFolderModal}
            chatId={chatId}
            onClose={() => setShowFolderModal(false)}
            onConnected={(info) => {
                if (!info) return;
                const count = info.files_processed ?? info.filesProcessed ?? 0;

                onSend({
                    type: "system",
                    text: `Carpeta conectada correctamente (${count} PDFs indexados).`,
                });

                // 🔹 refrescar documentos asociados / workspace
                if (typeof onDocumentsUpdated === "function") {
                    onDocumentsUpdated();
                }
            }}
        />
        </>
    );
}