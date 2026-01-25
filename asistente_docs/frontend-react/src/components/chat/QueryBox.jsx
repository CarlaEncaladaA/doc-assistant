import { useState } from "react";
import { Plus, Send, FileText, FolderOpen } from "lucide-react";
import UploadDocument from "../documents/UploadDocument";
import ModalPDF from "../documents/ModalPDF";
import ConnectFolderModal from "../documents/ConnectFolderModal";
import { useApi } from "../../hooks/useApi";

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function safeReadJson(res) {
    const ct = (res.headers.get("content-type") || "").toLowerCase();

    // si te devuelven HTML, evitamos el "Unexpected token <"
    if (!ct.includes("application/json")) {
        const text = await res.text().catch(() => "");
        return { __notJson: true, status: res.status, contentType: ct, text };
    }

    try {
        return await res.json();
    } catch (e) {
        return { __parseError: true, error: String(e) };
    }
}

    export default function QueryBox({ onSend, chatId, disabled, onDocumentsUpdated }) {
    const { queryDocuments, uploadDocument, listChatDocuments } = useApi();
    const [question, setQuestion] = useState("");
    const [showMenu, setShowMenu] = useState(false);
    const [showUpload, setShowUpload] = useState(false);
    const [showFolderModal, setShowFolderModal] = useState(false);
    const [loading, setLoading] = useState(false);
    const [pendingDocs, setPendingDocs] = useState(0);

    const canInteract = !loading && !disabled && !!chatId;

    // =============================
    //   ENVIAR MENSAJE NORMAL
    // =============================
    const send = async (e) => {
        e?.preventDefault();
        const trimmed = question.trim();
        if (!trimmed || !chatId) return;

        // ✅ Si hay PDFs en procesamiento, no consultes todavía (evita 400 "No hay documentos...")
        if (pendingDocs > 0) {
        onSend({
            type: "system",
            text: `Aún estoy procesando ${pendingDocs} documento(s). Espera a que termine y vuelve a preguntar.`,
        });
        return;
        }

        onSend({ type: "user", text: trimmed });
        setQuestion("");
        setLoading(true);

        try {
            // Get documents for this chat
            const chatDocs = await listChatDocuments(chatId);
            const docIds = chatDocs.documents?.map(doc => doc.document_id) || [];
            
            const data = await queryDocuments(chatId, trimmed, docIds);
            onSend({ type: "ai", text: data.answer || "Sin respuesta generada." });
        } catch (err) {
            console.error("Error querying documents:", err);
            onSend({ type: "error", text: err.message || "No se pudo conectar al servidor." });
        } finally {
            setLoading(false);
        }
    };

    // =============================
    //   SUBIR PDF REAL
    // =============================
    const uploadPDF = async (file) => {
        if (!file || !chatId) return;

        onSend({ type: "document", text: file.name });
        setLoading(true);
        setPendingDocs(prev => prev + 1); // Increment pending docs

        try {
            const data = await uploadDocument(chatId, file);
            const docId = data.document_id || data.doc_id || data.id;

            if (!docId) {
                onSend({
                    type: "error",
                    text: "El servidor no devolvió document_id.",
                });
                return;
            }

            onSend({
                type: "ai",
                text: `📄 Procesando "${file.name}": Extrayendo texto → Creando chunks → Generando embeddings → Indexando en FAISS...`,
            });

            // refresca inmediato
            if (onDocumentsUpdated) onDocumentsUpdated();

            // Documento ya procesado e indexado, marcar como completado
            setPendingDocs(prev => Math.max(0, prev - 1));
            onSend({
                type: "ai",
                text: `✅ Documento "${file.name}" completamente indexado: PDF → Texto → ${data.chunks_created || 'N'} Chunks → Embeddings → Base de Datos Vectorial (FAISS). Ya puedes hacer preguntas sobre este documento.`,
            });

        } catch (err) {
            setPendingDocs(prev => Math.max(0, prev - 1)); // Decrement on error
            console.error("Error uploading document:", err);
            onSend({ type: "error", text: err.message || "No se pudo conectar al servidor." });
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
            className="relative flex items-center w-full gap-3 px-4 py-3 rounded-full shadow-xl backdrop-blur-lg"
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
                className="flex items-center justify-center w-8 h-8 transition rounded-full disabled:opacity-50 disabled:cursor-not-allowed"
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
                className="absolute left-0 z-50 w-56 p-2 shadow-xl bottom-12 rounded-xl"
                style={{
                    background: "var(--bg-soft)",
                    border: "1px solid var(--border-soft)",
                }}
                >
                <button
                    type="button"
                    onClick={() => setShowUpload(true)}
                    className="flex items-center w-full gap-2 px-3 py-2 text-sm transition rounded-lg hover:opacity-80"
                >
                    <FileText size={16} />
                    Cargar PDF
                </button>

                <button
                    type="button"
                    onClick={connectFolder}
                    className="flex items-center w-full gap-2 px-3 py-2 text-sm transition rounded-lg hover:opacity-80"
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
                : pendingDocs > 0
                ? `Procesando ${pendingDocs} documento(s)...`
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
            className="flex items-center justify-center w-10 h-10 transition rounded-full active:scale-95 disabled:opacity-50 disabled:cursor-not-allowed"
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
            <h2 className="flex items-center gap-2 mb-4 text-xl font-semibold">
            Cargar PDF
            </h2>
            <UploadDocument onUploaded={uploadPDF} />

            {loading && (
            <div className="mt-4 flex items-center gap-3 text-sm text-[var(--text-soft)]">
                <div className="w-4 h-4 border-2 border-blue-500 rounded-full border-t-transparent animate-spin"></div>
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
            }}
        />
        </>
    );
}