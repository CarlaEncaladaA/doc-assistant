import { useState } from "react";
import { Plus, Send, FileText, FolderOpen } from "lucide-react";
import UploadDocument from "../documents/UploadDocument";
import ModalPDF from "../documents/ModalPDF";
import ConnectFolderModal from "../documents/ConnectFolderModal";

const API_BASE = import.meta.env.VITE_API_URL || "http://localhost:8000";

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

async function waitForDocProcessed(docId, timeoutMs = 180000) {
    if (!docId) return { ok: false, reason: "no-doc-id" };

    const start = Date.now();
    let delay = 800;

    while (Date.now() - start < timeoutMs) {
        let res;

        try {
        res = await fetch(`${API_BASE}/documents/${docId}/status`);
        } catch (e) {
        // fallo de red, seguimos intentando
        await sleep(delay);
        delay = Math.min(Math.round(delay * 1.25), 4000);
        continue;
        }

        if (!res.ok) {
        await sleep(delay);
        delay = Math.min(Math.round(delay * 1.25), 4000);
        continue;
        }

        // ✅ evita el "Unexpected token <" si vino HTML
        const contentType = (res.headers.get("content-type") || "").toLowerCase();
        if (!contentType.includes("application/json")) {
        // probablemente te devolvió HTML (frontend / error page)
        await sleep(delay);
        delay = Math.min(Math.round(delay * 1.25), 4000);
        continue;
        }

        let data = {};
        try {
        data = await res.json();
        } catch (e) {
        await sleep(delay);
        delay = Math.min(Math.round(delay * 1.25), 4000);
        continue;
        }

        const status =
        data.status || data.state || data.processing_status || data.doc_status;

        if (status === "ready" || status === "processed" || status === "done") {
        return { ok: true, status };
        }

        if (status === "error" || status === "failed") {
        throw new Error(data.detail || data.error || "Error procesando el documento.");
        }

        await sleep(delay);
        delay = Math.min(Math.round(delay * 1.25), 4000);
    }

    return { ok: false, reason: "timeout" };
}

    export default function QueryBox({ onSend, chatId, disabled, onDocumentsUpdated, docIds = [] }) {
    const [question, setQuestion] = useState("");
    const [showMenu, setShowMenu] = useState(false);
    const [showUpload, setShowUpload] = useState(false);
    const [showFolderModal, setShowFolderModal] = useState(false);
    const [loading, setLoading] = useState(false);
    const [pendingDocs, setPendingDocs] = useState(0);

    const canInteract = !disabled && !!chatId;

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
            body: JSON.stringify({ question: trimmed, doc_ids: docIds, stream: true }),
        });

        if (!res.ok) {
            // Handle non-streaming error
            let data = {};
            try {
                data = await res.json();
            } catch (err) {
                console.error("Error parseando JSON:", err);
            }
            onSend({
                type: "error",
                text: data.detail || data.error || `Error al procesar la consulta (HTTP ${res.status}).`,
            });
            return;
        }

        // Check if response is streaming
        const contentType = res.headers.get("content-type");
        if (contentType && contentType.includes("text/event-stream")) {
            // Handle streaming response
            const reader = res.body.getReader();
            const decoder = new TextDecoder();
            let fullMessage = "";
            let sources = [];
            let docCount = 0;
            let processingTime = 0;

            const readStream = async () => {
                try {
                    while (true) {
                        const { done, value } = await reader.read();
                        if (done) break;

                        const chunk = decoder.decode(value, { stream: true });
                        const lines = chunk.split('\n');

                        for (const line of lines) {
                            if (line.startsWith('data: ')) {
                                try {
                                    const data = JSON.parse(line.slice(6));
                                    
                                    if (data.chunk) {
                                        fullMessage += data.chunk;
                                        // Update the message in real-time
                                        onSend({ type: "ai", text: fullMessage, streaming: true });
                                    } else if (data.done) {
                                        sources = data.sources || [];
                                        docCount = data.doc_count || 0;
                                        processingTime = data.processing_time || 0;
                                        // Final update without streaming flag
                                        onSend({ type: "ai", text: fullMessage });
                                        break;
                                    } else if (data.error) {
                                        onSend({
                                            type: "error",
                                            text: `Error en streaming: ${data.error}`,
                                        });
                                        return;
                                    }
                                } catch (e) {
                                    console.error("Error parsing SSE data:", e);
                                }
                            }
                        }
                    }
                } catch (error) {
                    console.error("Error reading stream:", error);
                    onSend({
                        type: "error",
                        text: "Error al leer la respuesta en streaming.",
                    });
                }
            };

            await readStream();
        } else {
            // Handle non-streaming response
            let data = {};
            try {
                data = await res.json();
            } catch (err) {
                console.error("Error parseando JSON:", err);
            }

            if (res.ok) {
                onSend({ type: "ai", text: data.answer || "Sin respuesta generada." });
            } else {
                onSend({
                    type: "error",
                    text: data.detail || data.error || `Error al procesar la consulta (HTTP ${res.status}).`,
                });
            }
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
        setPendingDocs((p) => p + 1);

        const formData = new FormData();
        formData.append("file", file);
        setLoading(true);

        try {
            const res = await fetch(`${API_BASE}/chats/${chatId}/upload`, {
            method: "POST",
            body: formData,
            });

            const data = await safeReadJson(res);

            if (data?.__notJson) {
            onSend({
                type: "error",
                text: `El servidor respondió algo que no es JSON (posible HTML). Revisa consola/Network. HTTP ${res.status}`,
            });
            return;
            }
            if (data?.__parseError) {
            onSend({ type: "error", text: `No se pudo leer JSON: ${data.error}` });
            return;
            }

            if (!res.ok) {
            onSend({
                type: "error",
                text: data.detail || data.error || `Error al subir PDF (HTTP ${res.status}).`,
            });
            return;
            }

            const docId = data.doc_id || data.id;
            if (!docId) {
            onSend({
                type: "error",
                text: "El servidor no devolvió doc_id. Revisa la respuesta del endpoint /chats/{id}/upload.",
            });
            return;
            }

            onSend({
            type: "ai",
            text: `Documento "${file.name}" recibido. Procesando...`,
            });

            // refresca inmediato
            if (onDocumentsUpdated) onDocumentsUpdated();

            // NO BLOQUEAR: polling en background
            waitForDocProcessed(docId, 180000)
            .then((result) => {
                if (onDocumentsUpdated) onDocumentsUpdated();

                if (result?.ok) {
                onSend({
                    type: "ai",
                    text: `Documento "${file.name}" procesado y asociado al chat.`,
                });
                } else {
                onSend({
                    type: "system",
                    text: `Documento "${file.name}" sigue procesándose. Espera unos segundos y vuelve a abrir "Ver documentos del chat".`,
                });
                }
                setPendingDocs((p) => Math.max(0, p - 1));
            })
            .catch((e) => {
                onSend({ type: "error", text: String(e?.message || e) });
                if (onDocumentsUpdated) onDocumentsUpdated();
                setPendingDocs((p) => Math.max(0, p - 1));
            });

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
            disabled={!question.trim() || loading || !canInteract}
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