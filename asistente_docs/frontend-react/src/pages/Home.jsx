/* eslint-disable react-hooks/set-state-in-effect */
// src/pages/Home.jsx
import { useEffect, useRef, useState } from "react";
import ChatMessage from "../components/chat/ChatMessage";
import QueryBox from "../components/chat/QueryBox";
import TypingIndicator from "../components/chat/TypingIndicator";
import ChatTransitionWrapper from "../components/chat/ChatTransitionWrapper";
import DocumentsModal from "../components/documents/DocumentsModal";

const API_BASE = import.meta.env.VITE_API_URL || "http://localhost:8000";

export default function Home({
    chatId: initialChatId,
    onChatCreated,
    onChatUpdated,
    }) {
    const [messages, setMessages] = useState([]);
    const [isTyping, setIsTyping] = useState(false);

    const [chatId, setChatId] = useState(null);
    const [isCreatingChat, setIsCreatingChat] = useState(false);

    const [autoScroll] = useState(true);

    const [chatDocuments, setChatDocuments] = useState([]);
    const [showDocsModal, setShowDocsModal] = useState(false);

    const messagesEndRef = useRef(null);
    const creatingRef = useRef(null);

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

    const deriveTitle = (text) => {
        const t = (text || "").trim();
        if (!t) return "Nuevo chat";
        const words = t.replace(/\s+/g, " ").split(" ").slice(0, 7).join(" ");
        return words.length > 40 ? words.slice(0, 40).trim() + "…" : words;
    };


    // source: "user" | "document"
    const ensureChat = async ({ source, firstText, navigateOnCreate = false } = {}) => {
        if (chatId) return chatId;

        if (creatingRef.current) return creatingRef.current;

        setIsCreatingChat(true);

        const title = source === "user" ? deriveTitle(firstText) : "Nuevo chat";

        creatingRef.current = (async () => {
            const res = await fetch(`${API_BASE}/chats`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ title }),
            });
            if (!res.ok) throw new Error("Error creando chat");

            const data = await res.json();
            const newId = data.chat_id || data.id;

            setChatId(newId);

            // para que Sidebar lo vea
            if (onChatUpdated) onChatUpdated();

            // opcional: navegar (mejor solo si el primer evento fue "user")
            if (navigateOnCreate && onChatCreated) onChatCreated(newId);

            return newId;
        })().finally(() => {
            creatingRef.current = null;
            setIsCreatingChat(false);
        });

        return creatingRef.current;
    };

    // ───────────────────────────────────────────────
    // Cargar un chat existente desde backend
    // ───────────────────────────────────────────────
    const loadExistingChat = async (id, seq) => {
        try {
        const res = await fetch(`${API_BASE}/chats/${id}`);
        if (!res.ok) {
            console.error("No se pudo cargar el chat:", res.status, res.statusText);
            // Show error message to user
            setMessages([{
                type: "error",
                text: `Error al cargar el chat (HTTP ${res.status}). Es posible que el chat no exista o haya un problema de conexión.`
            }]);
            setIsCreatingChat(false);
            return;
        }

        const chat = await res.json();

        // ✅ si este fetch llegó tarde, ignorarlo
        if (loadSeqRef.current !== seq) return;

        setChatId(chat.id);
        setIsCreatingChat(false);

        // Process messages to split user messages with ai_text into separate messages
        const processedMessages = [];
        (chat.messages || []).forEach(msg => {
            processedMessages.push({ type: msg.type, text: msg.text });
            if (msg.ai_text) {
                processedMessages.push({ type: "ai", text: msg.ai_text });
            }
        });

        setMessages(processedMessages);

        // If this is a new chat with no messages, add a welcome message
        /*if (!chat.messages || chat.messages.length === 0) {
            setMessages([{
                type: "ai",
                text: "¡Hola! Pregunta sobre tus PDFs o conecta una carpeta para analizarlos."
            }]);
        }*/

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
        }
    };

    // ───────────────────────────────────────────────
    // Crear un nuevo chat localmente (solo en frontend)
    // ───────────────────────────────────────────────
    const createNewChat = async () => {
        const newId = crypto.randomUUID();
        setChatId(newId);
        setMessages([]);
        setChatDocuments([]);
        setIsCreatingChat(false);

        if (onChatCreated) onChatCreated(newId);
        
        return newId;
    };

    // ───────────────────────────────────────────────
    // Inicialización del chat (cargar existente o esperar primer mensaje)
    // ───────────────────────────────────────────────
    useEffect(() => {
        const seq = ++loadSeqRef.current;

        setMessages([]);
        setChatId(null);
        setIsCreatingChat(false);
        setIsTyping(false);
        setChatDocuments([]);

        const init = async () => {
        if (initialChatId) {
            await loadExistingChat(initialChatId, seq);
        }
        // No crear chat automáticamente - solo cuando se envíe el primer mensaje
        };

        init();
    }, [initialChatId]);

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
        // Si no hay chatId, crear uno primero
        //let currentChatId = chatId;
        //if (!currentChatId) {
            //currentChatId = await createNewChat();
            //if (!currentChatId) return;
        //}

        // Nuevo flujo -> payload es un objeto { type, text }
        if (!payload || typeof payload !== "object" || !("type" in payload)) return;

        // si QueryBox te manda chatId efectivo, úsalo
        if (payload.chatId && payload.chatId !== chatId) {
            setChatId(payload.chatId);
        }

        const { type, text } = payload;
        const isFirstInteraction = messages.length === 0;

        switch (type) {
            case "user":
                addMessage("user", text);
                setIsTyping(true);
                if (isFirstInteraction && onChatUpdated) onChatUpdated();
                break;

            case "document":
                addMessage("document", text);
                if (isFirstInteraction && onChatUpdated) onChatUpdated();
                break;

            case "ai":
                setMessages((prev) => {
                    const last = prev[prev.length - 1];
                    const nextText = text || "Sin respuesta";
                    if (last && last.type === "ai") {
                        return [...prev.slice(0, -1), { ...last, text: nextText }];
                    }
                    return [...prev, { type: "ai", text: nextText }];
                });
                if (!payload.streaming) setIsTyping(false);
                break;

            case "error":
            case "system":
                addMessage(type === "system" ? "ai" : type, text);
                setIsTyping(false);
                if (isFirstInteraction && onChatUpdated) onChatUpdated();
                break;

            default:
                addMessage(payload.type || "system", text ?? "");
                setIsTyping(false);
                break;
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
        <div className="flex flex-col w-full h-full">
            <header className="px-6 pt-6 pb-4 border-b border-[var(--border-soft)] flex items-center justify-between">
                <div>
                    <p className="text-sm" style={{ color: "var(--text-soft)" }}>
                        Chat · Gemma 3 (4B)
                    </p>
                </div>

                <button
                    onClick={() => setShowDocsModal(true)}
                    className="text-sm px-3 py-1.5 rounded-lg border"
                    style={{
                        borderColor: "color-mix(in srgb, var(--border-soft) 70%, #000 30%)",
                        color: "color-mix(in srgb, var(--text-soft) 70%, #000 30%)",
                    }}
                >
                    Documentos
                </button>
            </header>

            <main className="flex-1 px-6 py-4 overflow-y-auto">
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
                    disabled={isCreatingChat}
                    onDocumentsUpdated={refreshDocuments}
                    ensureChat={ensureChat}
                    //docIds={chatDocuments.map(d => d.id)}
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
