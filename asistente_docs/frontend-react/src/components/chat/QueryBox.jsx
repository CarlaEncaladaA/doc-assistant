import { useState } from "react";
import { Plus, Send } from "lucide-react";
import UploadDocument from "../documents/UploadDocument";
import ModalPDF from "../documents/ModalPDF";

/*const API_BASE = "http://localhost:8000";*/
const API_BASE = import.meta.env.VITE_API_URL;

export default function QueryBox({ onSend, chatId, disabled, onDocumentsUpdated }) {
    const [question, setQuestion] = useState("");
    const [showUpload, setShowUpload] = useState(false);
    const [loading, setLoading] = useState(false);

    const canInteract = !loading && !disabled && !!chatId;

    const send = async (e) => {
        e?.preventDefault();
        if (!question.trim() || !chatId) return;

        onSend({ type: "user", text: question });

        const msg = question;
        setQuestion("");
        setLoading(true);

        try {
            const res = await fetch(`${API_BASE}/chats/${chatId}/query`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ 
                    question: msg,
                    doc_ids: [] // NECESARIO para que FastAPI no de error
                }),
            });

            const data = await res.json();

            if (res.ok) {
                onSend({ type: "ai", text: data.answer });
            } else {
                onSend({
                    type: "error",
                    text: data.detail || data.error || "Error al procesar la consulta",
                });
            }
        } catch {
            onSend({ type: "error", text: "No se pudo conectar al servidor" });
        }

        setLoading(false);
    };

    const uploadPDF = async (file) => {
        if (!file || !chatId) return;

        // Mostrar burbuja de documento
        onSend({ type: "document", text: file.name });

        const formData = new FormData();
        formData.append("file", file);

        setLoading(true);

        try {
            const res = await fetch(`${API_BASE}/chats/${chatId}/upload`, {
                method: "POST",
                body: formData,
            });

            const data = await res.json();

            if (res.ok) {
                onSend({
                    type: "ai",
                    text: `Documento "${file.name}" cargado y asociado al chat.`,
                });

                // 🔥 VERY IMPORTANT: avisar al Home.jsx que recargue los documentos
                if (onDocumentsUpdated) onDocumentsUpdated();
            } else {
                onSend({
                    type: "error",
                    text: data.detail || data.error || "Error al subir PDF",
                });
            }
        } catch {
            onSend({ type: "error", text: "No se pudo conectar al servidor" });
        }

        setLoading(false);
        setShowUpload(false);
    };

    return (
        <>
            {/* QUERY BOX */}
            <form
                onSubmit={send}
                className="
                    w-full flex items-center gap-3 px-4 py-3 
                    rounded-full shadow-xl backdrop-blur-lg relative

                    bg-white text-gray-900 border border-gray-300
                    dark:bg-[#1a1a1a] dark:text-gray-200 dark:border-[#2a2a2a]
                "
            >
                <button
                    type="button"
                    onClick={() => canInteract && setShowUpload(true)}
                    disabled={!canInteract}
                    className="
                        w-8 h-8 flex items-center justify-center rounded-full 
                        border border-gray-400/40 dark:border-[#2e2e2e]
                        hover:bg-gray-200 dark:hover:bg-[#2a2a2a] transition
                        disabled:opacity-50 disabled:cursor-not-allowed
                    "
                >
                    <Plus size={18} />
                </button>

                <input
                    type="text"
                    className="
                        flex-1 bg-transparent outline-none 
                        text-gray-900 dark:text-gray-200 placeholder-gray-500
                    "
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

                <button
                    type="submit"
                    disabled={!question.trim() || !canInteract}
                    className="
                        w-10 h-10 flex items-center justify-center rounded-full 
                        bg-white dark:bg-[#333]
                        text-black dark:text-white
                        hover:bg-gray-200 dark:hover:bg-[#444]
                        transition active:scale-95
                        disabled:bg-gray-400 disabled:cursor-not-allowed
                    "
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
                    <div className="mt-4 flex items-center gap-3 text-sm text-gray-600 dark:text-gray-400">
                        <div className="w-4 h-4 border-2 border-blue-500 border-t-transparent rounded-full animate-spin"></div>
                        Procesando documento...
                    </div>
                )}
            </ModalPDF>
        </>
    );
}