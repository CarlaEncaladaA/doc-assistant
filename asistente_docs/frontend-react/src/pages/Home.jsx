import { useEffect, useRef, useState } from "react";
import ChatMessage from "../components/chat/ChatMessage";
import QueryBox from "../components/chat/QueryBox";
import TypingIndicator from "../components/chat/TypingIndicator";
import ChatTransitionWrapper from "../components/chat/ChatTransitionWrapper";
import DocumentsModal from "../components/documents/DocumentsModal";

const API_BASE = import.meta.env.VITE_API_URL;

export default function Home({ chatKey }) {
    const [messages, setMessages] = useState([]);
    const [isTyping, setIsTyping] = useState(false);

    const [chatId, setChatId] = useState(null);
    const [isCreatingChat, setIsCreatingChat] = useState(true);

    const scrollRef = useRef(null);
    const [autoScroll, setAutoScroll] = useState(true);

    const [chatDocuments, setChatDocuments] = useState([]);
    const [showDocsModal, setShowDocsModal] = useState(false);

    // Crear chat al cargar o reiniciar
    useEffect(() => {
        localStorage.removeItem("chatId");
        setMessages([]);
        setChatId(null);
        setIsCreatingChat(true);

        const createChat = async () => {
            try {
                const res = await fetch(`${API_BASE}/chats`, { method: "POST" });
                const data = await res.json();
                if (res.ok && data.chat_id) {
                    setChatId(data.chat_id);
                    localStorage.setItem("chatId", data.chat_id);
                }
            } catch (err) {
                console.error("Error creando chat:", err);
            } finally {
                setIsCreatingChat(false);
            }
        };

        createChat();
    }, [chatKey]);

    const refreshDocuments = async () => {
        if (!chatId) return;

        try {
            const resChat = await fetch(`${API_BASE}/chats/${chatId}`);
            const chat = await resChat.json();
            if (!resChat.ok) return;

            const docIds = chat.document_ids || [];
            if (docIds.length === 0) {
                setChatDocuments([]);
                return;
            }

            const resDocs = await fetch(`${API_BASE}/documents`);
            const allDocs = await resDocs.json();

            const filtered = allDocs.filter((d) => docIds.includes(d.id));
            setChatDocuments(filtered);
        } catch (e) {
            console.error("Error refrescando documentos:", e);
        }
    };

    useEffect(() => {
        if (!chatId) return;

        refreshDocuments();

        const loadMessages = async () => {
            try {
                const res = await fetch(`${API_BASE}/chats/${chatId}`);
                const chat = await res.json();

                if (res.ok && chat.messages) {
                    setMessages(chat.messages);
                }
            } catch (err) {
                console.error("Error cargando historial:", err);
            }
        };

        loadMessages();
    }, [chatId]);

    const addMessage = (msg) => {
        if (msg.type === "ai") {
            setIsTyping(true);
            setTimeout(() => {
                setIsTyping(false);
                setMessages((prev) => [...prev, msg]);
            }, 600);
        } else {
            setMessages((prev) => [...prev, msg]);
        }
    };

    const handleScroll = () => {
        const el = scrollRef.current;
        if (!el) return;
        const bottom =
            el.scrollTop + el.clientHeight >= el.scrollHeight - 50;
        setAutoScroll(bottom);
    };

    useEffect(() => {
        if (autoScroll && scrollRef.current) {
            scrollRef.current.scrollTo({
                top: scrollRef.current.scrollHeight,
                behavior: "smooth",
            });
        }
    }, [messages, isTyping, autoScroll]);

    return (
        <div
            className="
                flex flex-col 
                h-screen w-full
                overflow-hidden
            "
            style={{
                background: "var(--bg)",
                color: "var(--text)",
            }}
        >
            {/* HEADER FIJO */}
            <header
                className="shrink-0 w-full px-6 py-3 flex items-center justify-between backdrop-blur-md"
                style={{
                    background: "var(--bg-header)",
                    borderBottom: "1px solid var(--border-soft)",
                }}
            >
                <p className="text-xs text-[var(--text-soft)]">
                    Asistente listo para analizar tus documentos
                </p>

                <button
                    onClick={() => setShowDocsModal(true)}
                    className="
                        flex items-center gap-1 px-3 py-1.5
                        rounded-lg text-sm shadow-sm hover:opacity-90 transition
                    "
                    style={{
                        background: "var(--bg-soft)",
                        border: "1px solid var(--border-soft)",
                    }}
                >
                    📁 Documentos ({chatDocuments.length})
                </button>
            </header>

            {/* CONTENIDO SCROLLEABLE */}
            <div
                ref={scrollRef}
                onScroll={handleScroll}
                className="flex-1 overflow-y-auto px-10 py-6"
                style={{
                    background: "var(--bg-chat)",
                }}
            >
                <ChatTransitionWrapper keyId="chat">
                    {messages.length === 0 ? (
                        <div className="w-full flex justify-center">
                            <h2 className="text-center text-xl mt-24 opacity-70">
                                {isCreatingChat
                                    ? "Inicializando tu chat..."
                                    : "¡Hola! ¿En qué debemos profundizar hoy?"}
                            </h2>
                        </div>
                    ) : (
                        messages.map((msg, i) => (
                            <ChatMessage
                                key={i}
                                type={msg.type}
                                text={msg.text}
                            />
                        ))
                    )}

                    {isTyping && (
                        <div className="flex justify-start">
                            <TypingIndicator />
                        </div>
                    )}
                </ChatTransitionWrapper>
            </div>

            {/* FOOTER FIJO */}
            <footer
                className="shrink-0 px-6 py-4 backdrop-blur-md"
                style={{
                    background: "var(--bg-footer)",
                    borderTop: "1px solid var(--border-soft)",
                    boxShadow: "var(--shadow-soft)",
                }}
            >
                <QueryBox
                    onSend={addMessage}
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