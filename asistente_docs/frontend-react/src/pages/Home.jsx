// src/pages/Home.jsx
import { useEffect, useRef, useState } from "react";
import ChatMessage from "../components/chat/ChatMessage";
import QueryBox from "../components/chat/QueryBox";
import TypingIndicator from "../components/chat/TypingIndicator";
import ChatTransitionWrapper from "../components/chat/ChatTransitionWrapper";
import DocumentsModal from "../components/documents/DocumentsModal";

const API_BASE = import.meta.env.VITE_API_URL || "http://localhost:8000";

export default function Home({
    chatKey,
    selectedChatId,
    onChatCreated,
    onChatUpdated,
    newChatTitle, // título inicial opcional para el nuevo chat
    }) {
    const [messages, setMessages] = useState([]);
    const [isTyping, setIsTyping] = useState(false);

    const [chatId, setChatId] = useState(null);
    const [isCreatingChat, setIsCreatingChat] = useState(true);

    const [autoScroll] = useState(true);

    const [chatDocuments, setChatDocuments] = useState([]);
    const [showDocsModal, setShowDocsModal] = useState(false);

    const messagesEndRef = useRef(null);

    // ✅ token para evitar race conditions (cargas cruzadas al cambiar de chat)
    const loadSeqRef = useRef(0);

    // ───────────────────────────────────────────────
    // Scroll automático al final del chat
    // ───────────────────────────────────────────────
    useEffect(() => {
        if (!autoScroll) return;
        if (messagesEndRef.current) {
        messagesEndRef.current.scrollIntoView({ behavior: "smooth" });
        }
    }, [messages, autoScroll]);

    // ───────────────────────────────────────────────
    // Cargar documentos asociados a un chat (por ids)
    // ───────────────────────────────────────────────
    const loadDocumentsForChat = async (documentIds = []) => {
        try {
        if (!Array.isArray(documentIds) || documentIds.length === 0) {
            setChatDocuments([]);
            return;
        }

        const docsRes = await fetch(`${API_BASE}/documents`);
        if (!docsRes.ok) return;

        const docs = await docsRes.json();

        const idSet = new Set(documentIds);
        const filtered = docs.filter((d) => documentIds.includes(d.id || d._id));
        setChatDocuments(filtered);
        } catch (err) {
        console.error("Error cargando documentos del chat", err);
        }
    };

    // ───────────────────────────────────────────────
    // Cargar un chat existente desde backend
    // ───────────────────────────────────────────────
    const loadExistingChat = async (id, seq) => {
        try {
        const res = await fetch(`${API_BASE}/chats/${id}`);
        if (!res.ok) {
            console.error("No se pudo cargar el chat, creando uno nuevo");
            await createNewChat(seq);
            return;
        }

        const chat = await res.json();

        // ✅ si este fetch llegó tarde, ignorarlo
        if (loadSeqRef.current !== seq) return;

        setChatId(chat.id);
        setIsCreatingChat(false);
        setMessages(chat.messages || []);

        // ✅ CLAVE: cargar documentos desde el endpoint dedicado
        try {
            const docsRes = await fetch(`${API_BASE}/chats/${chat.id}/documents`);
            if (docsRes.ok) {
                const docsData = await docsRes.json();
                setChatDocuments(docsData.documents || []);
            } else {
                setChatDocuments([]);
            }
        } catch (err) {
            console.error("Error cargando documentos del chat", err);
            setChatDocuments([]);
        }
        } catch (err) {
        console.error("Error al cargar chat existente", err);
        await createNewChat(seq);
        }
    };

    // ───────────────────────────────────────────────
    // Crear un nuevo chat (con título opcional)
    // ───────────────────────────────────────────────
    const createNewChat = async (seq) => {
        try {
        setIsCreatingChat(true);

        // Enviar título si viene desde App (Nuevo chat con nombre)
        const payload =
            newChatTitle && newChatTitle.trim() ? { title: newChatTitle.trim() } : null;

        const res = await fetch(`${API_BASE}/chats`, {
            method: "POST",
            headers: payload ? { "Content-Type": "application/json" } : undefined,
            body: payload ? JSON.stringify(payload) : undefined,
        });
        if (!res.ok) throw new Error("Error creando chat");

        const data = await res.json();
        const newId = data.chat_id || data.id;

        // ✅ si este create llegó tarde, ignorarlo
        if (loadSeqRef.current !== seq) return;

        setChatId(newId);
        setMessages([]);
        setChatDocuments([]); // ✅ importante para que el modal no se quede con docs viejos
        setIsCreatingChat(false);

        if (onChatCreated) onChatCreated(newId);
        } catch (err) {
        console.error(err);
        }
    };

    // ───────────────────────────────────────────────
    // Inicialización del chat (nuevo o existente)
    // ───────────────────────────────────────────────
    useEffect(() => {
        const seq = ++loadSeqRef.current;

        setMessages([]);
        setChatId(null);
        setIsCreatingChat(true);
        setIsTyping(false);
        setChatDocuments([]); // ✅ evita “fantasmas” al cambiar rápido

        const init = async () => {
        if (selectedChatId) {
            await loadExistingChat(selectedChatId, seq);
            return;
        }

        // ✅ si el usuario está creando un chat nuevo, créalo sí o sí
        if (newChatTitle && newChatTitle.trim()) {
            await createNewChat(seq);
            return;
        }

        // Always create new chat on refresh
        await createNewChat(seq);
        };

        init();
    }, [chatKey, selectedChatId, newChatTitle]);

    // ───────────────────────────────────────────────
    // Manejo de mensajes en memoria
    // ───────────────────────────────────────────────
    const addMessage = (type, text) => {
        setMessages((prev) => [...prev, { type, text }]);
    };

    // ───────────────────────────────────────────────
    // Manejo de preguntas de usuario / respuestas IA
    // ───────────────────────────────────────────────
    const handleUserQuestion = async (payload) => {
        if (!chatId) return;

        // Caso 1: nuevo flujo -> payload es un objeto { type, text }
        if (payload && typeof payload === "object" && "type" in payload) {
        const { type, text } = payload;

        // mensaje del usuario
        if (type === "user") {
            const isFirstUserMessage = messages.length === 0;
            addMessage("user", text);
            setIsTyping(true);

            // avisar al sidebar para que refresque el título cuando el backend lo genere
            if (isFirstUserMessage && onChatUpdated) {
            onChatUpdated();
            }
            return;
        }

        // subida de documento (se muestra en chat y vuelve visible el chat en historial)
        if (type === "document") {
            const isFirstInteraction = messages.length === 0;
            addMessage("document", text);
            if (isFirstInteraction && onChatUpdated) {
                onChatUpdated();
            }
            return;
        }

        // respuesta de la IA
        if (type === "ai") {
            // ✅ Evita duplicar la respuesta final cuando se usa streaming.
            // En streaming: vamos actualizando el último mensaje AI.
            // En el "done": reemplazamos el último AI (si existe) en vez de agregar uno nuevo.
            setMessages((prev) => {
                const last = prev[prev.length - 1];
                const nextText = text || "Sin respuesta";

                // Si ya existe un mensaje AI al final, lo actualizamos.
                if (last && last.type === "ai") {
                    const next = [...prev];
                    next[next.length - 1] = { ...last, text: nextText };
                    return next;
                }

                // Si no existe AI todavía (primer chunk), lo agregamos.
                return [...prev, { type: "ai", text: nextText }];
            });

            // cuando llega el final (streaming=false) apagamos typing
            if (!payload.streaming) setIsTyping(false);
            return;
        }

        // mensajes de error / sistema / documento
        if (type === "error" || type === "document" || type === "system") {
            const isFirstInteraction = messages.length === 0;
            // los de sistema se muestran como si fueran de la IA
            const mappedType = type === "system" ? "ai" : type;
            addMessage(mappedType, text);
            setIsTyping(false);
            if (isFirstInteraction && onChatUpdated) {
                onChatUpdated();
            }
            return;
        }

        // cualquier otro tipo raro: al menos lo mostramos
        addMessage(payload.type || "system", text ?? "");
        setIsTyping(false);
        return;
        }

        // Caso 2: compatibilidad con el flujo antiguo -> payload es un string (pregunta)
        const question = String(payload ?? "").trim();
        if (!question) return;

        const isFirstUserMessage = messages.length === 0;

        addMessage("user", question);
        setIsTyping(true);
        try {
        const res = await fetch(`${API_BASE}/chats/${chatId}/query`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ question }),
        });
        if (!res.ok) {
            const errData = await res.json().catch(() => ({}));
            const msg = errData.detail || "Error procesando la consulta";
            addMessage("error", msg);
            return;
        }
        const data = await res.json();
        addMessage("ai", data.answer || "Sin respuesta");

        if (isFirstUserMessage && onChatUpdated) {
            onChatUpdated();
        }
        } catch (err) {
        console.error(err);
        addMessage("error", "Error de conexión con el servidor.");
        } finally {
        setIsTyping(false);
        }
    };

    // ───────────────────────────────────────────────
    // Refrescar documentos asociados al chat
    // ───────────────────────────────────────────────
    const refreshDocuments = async () => {
        if (!chatId) return;

        try {
            // ✅ Use the dedicated endpoint for chat documents
            const res = await fetch(`${API_BASE}/chats/${chatId}/documents`);
            if (!res.ok) return;

            const data = await res.json();
            setChatDocuments(data.documents || []);
        } catch (err) {
            console.error("Error refrescando documentos del chat", err);
        }
    };

    // ───────────────────────────────────────────────
    // Render
    // ───────────────────────────────────────────────
    return (
        <div className="flex flex-col h-full w-full">
            <header className="px-6 pt-6 pb-4 border-b border-[var(--border-soft)] flex items-center justify-between">
                <div>
                    <p className="text-sm" style={{ color: "var(--text-soft)" }}>
                        Chats con PDFs y consultas inteligentes basadas en RAG.
                    </p>
                </div>

                <button
                    onClick={() => setShowDocsModal(true)}
                    className="text-sm px-3 py-1.5 rounded-lg border"
                    style={{
                        borderColor: "var(--border-soft)",
                        color: "var(--text-soft)",
                    }}
                >
                    Ver documentos del chat
                </button>
            </header>

            <main className="flex-1 overflow-y-auto px-6 py-4">
                <ChatTransitionWrapper>
                    {messages.map((m, idx) => (
                        <ChatMessage key={idx} type={m.type} text={m.text} />
                    ))}

                    {isTyping && <TypingIndicator />}

                    <div ref={messagesEndRef} />
                </ChatTransitionWrapper>
            </main>

            <footer className="px-6 pb-6 pt-3 border-t border-[var(--border-soft)]">
                <QueryBox
                    onSend={handleUserQuestion}
                    chatId={chatId}
                    disabled={isCreatingChat || !chatId}
                    onDocumentsUpdated={refreshDocuments}
                    docIds={chatDocuments.map(d => d.id)}
                />
            </footer>

            <DocumentsModal
                open={showDocsModal}
                onClose={() => setShowDocsModal(false)}
                documents={chatDocuments}
            />
        </div>
    );
}