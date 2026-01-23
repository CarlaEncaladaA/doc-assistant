// src/pages/Home.jsx
import { useEffect, useRef, useState } from "react";
import ChatMessage from "../components/chat/ChatMessage";
import QueryBox from "../components/chat/QueryBox";
import TypingIndicator from "../components/chat/TypingIndicator";
import ChatTransitionWrapper from "../components/chat/ChatTransitionWrapper";
import DocumentsModal from "../components/documents/DocumentsModal";

const API_BASE = import.meta.env.VITE_API_URL;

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
    // Cargar documentos asociados a un chat
    // ───────────────────────────────────────────────
    const loadDocumentsForChat = async (targetChatId) => {
        try {
        const [chatRes, docsRes] = await Promise.all([
            fetch(`${API_BASE}/chats/${targetChatId}`),
            fetch(`${API_BASE}/documents`),
        ]);
        if (!chatRes.ok || !docsRes.ok) return;

        const chat = await chatRes.json();
        const docs = await docsRes.json();

        const ids = chat.document_ids || [];
        const filtered = docs.filter((d) => ids.includes(d.id));
        setChatDocuments(filtered);
        } catch (err) {
        console.error("Error cargando documentos del chat", err);
        }
    };

    // ───────────────────────────────────────────────
    // Cargar un chat existente desde backend
    // ───────────────────────────────────────────────
    const loadExistingChat = async (id) => {
        try {
            const res = await fetch(`${API_BASE}/chats/${id}`);
            if (!res.ok) {
                console.error("No se pudo cargar el chat, creando uno nuevo");
                await createNewChat();
                return;
        }
        const chat = await res.json();
        setChatId(chat.id);
        setIsCreatingChat(false);
        setMessages(chat.messages || []);
        localStorage.setItem("chatId", chat.id);
        loadDocumentsForChat(chat.id);
        } catch (err) {
        console.error("Error al cargar chat existente", err);
        await createNewChat();
        }
    };

    // ───────────────────────────────────────────────
    // Crear un nuevo chat (con título opcional)
    // ───────────────────────────────────────────────
    const createNewChat = async () => {
        try {
            setIsCreatingChat(true);

            // Enviar título si viene desde App (Nuevo chat con nombre)
            const payload =
                newChatTitle && newChatTitle.trim()
                ? { title: newChatTitle.trim() }
                : null;

            const res = await fetch(`${API_BASE}/chats`, {
                method: "POST",
                headers: payload ? { "Content-Type": "application/json" } : undefined,
                body: payload ? JSON.stringify(payload) : undefined,
            });
            if (!res.ok) throw new Error("Error creando chat");
            
            const data = await res.json();
            const newId = data.chat_id || data.id;

            setChatId(newId);
            setMessages([]);
            setIsCreatingChat(false);
            localStorage.setItem("chatId", newId);

            if (onChatCreated) onChatCreated(newId);
        } catch (err) {
            console.error(err);
        }
    };

    // ───────────────────────────────────────────────
    // Inicialización del chat (nuevo o existente)
    // ───────────────────────────────────────────────
    useEffect(() => {
        setMessages([]);
        setChatId(null);
        setIsCreatingChat(true);

        const init = async () => {
            if (selectedChatId) {
                await loadExistingChat(selectedChatId);
                return;
            }
            const stored = localStorage.getItem("chatId");
            if (stored) {
                await loadExistingChat(stored);
            } else {
                await createNewChat();
            }
        };

        init();
    }, [chatKey, selectedChatId]);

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

            // respuesta de la IA
            if (type === "ai") {
                addMessage("ai", text || "Sin respuesta");
                setIsTyping(false);
                return;
            }

            // mensajes de error / sistema / documento
            if (type === "error" || type === "document" || type === "system") {
                // los de sistema se muestran como si fueran de la IA
                const mappedType = type === "system" ? "ai" : type;
                addMessage(mappedType, text);
                setIsTyping(false);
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
        await loadDocumentsForChat(chatId);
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