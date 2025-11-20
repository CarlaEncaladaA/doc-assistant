import { useEffect, useRef, useState } from "react";
import ChatMessage from "../components/chat/ChatMessage";
import QueryBox from "../components/chat/QueryBox";
import TypingIndicator from "../components/chat/TypingIndicator";
import ChatTransitionWrapper from "../components/chat/ChatTransitionWrapper";
import DocumentsModal from "../components/documents/DocumentsModal";
import { Settings } from "lucide-react";

/*const API_BASE = "http://localhost:8000";*/
const API_BASE = import.meta.env.VITE_API_URL;

export default function Home({ theme, onToggleTheme }) {
    const [messages, setMessages] = useState([]);
    const [isTyping, setIsTyping] = useState(false);
    const [showConfig, setShowConfig] = useState(false);

    const [chatId, setChatId] = useState(null);
    const [isCreatingChat, setIsCreatingChat] = useState(true);

    const scrollRef = useRef(null);
    const [autoScroll, setAutoScroll] = useState(true);

    const [chatDocuments, setChatDocuments] = useState([]);
    const [showDocsModal, setShowDocsModal] = useState(false);

    const [alert, setAlert] = useState(null);


    // Crear o recuperar chat
    useEffect(() => {
        /*const existing = localStorage.getItem("chatId");
        if (existing) {
            setChatId(existing);
            setIsCreatingChat(false);
            return;
        }*/
       // Siempre iniciar un chat nuevo
        localStorage.removeItem("chatId");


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
    }, []);

    // Función usada por QueryBox para actualizar el contador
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

            const filtered = allDocs.filter(d => docIds.includes(d.id));
            setChatDocuments(filtered);
        } catch (e) {
            console.error("Error refrescando documentos:", e);
        }
    };

    const deleteDocument = async (docId) => {
        if (!chatId) return;

        try {
            const res = await fetch(`${API_BASE}/chats/${chatId}/documents/${docId}`, {
                method: "DELETE"
            });

            if (!res.ok) {
                showAlert("No se pudo eliminar el documento", "error");
                return;
            }

            const deletedDoc = chatDocuments.find(d => d.id === docId);

            // 1) Quita documento de la lista
            setChatDocuments(prev => prev.filter(doc => doc.id !== docId));

            // 2) Borra burbuja del chat
            if (deletedDoc) {
                setMessages(prev =>
                    prev.filter(msg => !(msg.type === "document" && msg.text === deletedDoc.filename))
                );
            }

            showAlert("Documento eliminado");
        } catch (err) {
            showAlert("Error inesperado", "error");
        }
    };

    const showAlert = (text, type = "success") => {
        setAlert({ text, type, leaving: false });

        // Primero se muestra el toast por 2s
        setTimeout(() => {
            setAlert(prev => ({ ...prev, leaving: true })); // activa animación exit
        }, 2000);

        // Luego se remueve
        setTimeout(() => {
            setAlert(null);
        }, 2400);
    };

    // Alerta flotante (éxito / error)
    const AlertToast = () => {
        if (!alert) return null;

        const baseStyle = `
            fixed bottom-6 right-6 
            px-4 py-3 rounded-2xl shadow-2xl 
            flex items-center gap-3 z-[9999]
            border backdrop-blur-xl
        `;

        const colorStyle =
            alert.type === "success"
                ? "bg-green-500/20 border-green-400/30 text-green-200"
                : "bg-red-500/20 border-red-400/30 text-red-200";

        return (
            <div
                className={`${baseStyle} ${colorStyle} ${
                    alert.leaving ? "toast-exit" : "toast-enter"
                }`}
            >
                <span className="text-xl">
                    {alert.type === "success" ? "✔️" : "⚠️"}
                </span>

                <p className="font-medium">{alert.text}</p>
            </div>
        );
    };

    // Cargar historial + documentos iniciales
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

    // Manejo de mensajes
    const addMessage = (msg) => {
        if (msg.type === "ai") {
            setIsTyping(true);
            setTimeout(() => {
                setIsTyping(false);
                setMessages(prev => [...prev, msg]);
            }, 600);
        } else {
            setMessages(prev => [...prev, msg]);
        }
    };

    const handleScroll = () => {
        const el = scrollRef.current;
        if (!el) return;
        const bottom = el.scrollTop + el.clientHeight >= el.scrollHeight - 50;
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
                h-full w-full flex flex-col relative overflow-hidden
                bg-[#F5F7FA] text-gray-900
                dark:bg-[#0f0f0f] dark:text-gray-200
                transition-all
            "
        >
            {/* Header */}
            <div className="absolute top-3 right-6 flex items-center gap-3 z-20">

                <button
                    onClick={() => setShowDocsModal(true)}
                    className="
                        flex items-center gap-1 px-3 py-1.5 
                        rounded-lg border border-white/20 
                        bg-white/10 dark:bg-[#222] hover:bg-white/20
                        transition text-sm
                    "
                >
                    📁 Documentos ({chatDocuments.length})
                </button>

                <div className="relative">
                    <button
                        onClick={() => setShowConfig(prev => !prev)}
                        className="text-gray-600 dark:text-gray-300 hover:text-black dark:hover:text-white transition"
                    >
                        <Settings size={22} />
                    </button>

                    {showConfig && (
                        <div
                            className="absolute right-0 mt-2 w-60 rounded-lg shadow-xl p-4 text-sm space-y-3
                                    bg-[var(--bg-soft)] border border-[var(--border)] text-[var(--text)] z-30"
                        >
                            <p className="font-semibold">Opciones</p>
                            <hr className="border-gray-300 dark:border-white/10" />

                            <button
                                onClick={onToggleTheme}
                                className="w-full text-left px-2 py-2 rounded-md 
                                        transition bg-[var(--input-bg)] hover:opacity-80"
                            >
                                {theme === "dark" ? "Cambiar a modo Claro" : "Cambiar a modo Oscuro"}
                            </button>

                            <button
                                className="w-full text-left px-2 py-2 rounded-md
                                        hover:bg-[var(--input-bg)] text-[var(--text-soft)] hover:text-[var(--text)]"
                            >
                                Conexión con PDFs
                            </button>
                        </div>
                    )}
                </div>
            </div>

            {/* Bienvenida */}
            {messages.length === 0 && (
                <h1 className="text-3xl px-8 pt-20 text-[var(--text)]">
                    {isCreatingChat
                        ? "Inicializando tu chat..."
                        : "¡Hola! ¿En qué debemos profundizar hoy?"}
                </h1>
            )}

            {/* Mensajes */}
            <ChatTransitionWrapper keyId="chat">
                <div
                    ref={scrollRef}
                    onScroll={handleScroll}
                    className="
                        flex-1 overflow-y-auto px-8 py-6 space-y-4 mt-20 
                        bg-[#F5F7FA] dark:bg-[#121212]
                        transition-all
                    "
                >
                    {messages.map((msg, i) => (
                        <ChatMessage key={i} type={msg.type} text={msg.text} />
                    ))}

                    {isTyping && (
                        <div className="flex justify-start">
                            <TypingIndicator />
                        </div>
                    )}
                </div>
            </ChatTransitionWrapper>

            {/* Input */}
            <div
                className="w-full px-6 py-4 border-t backdrop-blur-md mt-auto"
                style={{ background: "var(--bg-soft)", borderColor: "var(--border)" }}
            >
                <QueryBox
                    onSend={addMessage}
                    chatId={chatId}
                    disabled={isCreatingChat || !chatId}
                    onDocumentsUpdated={refreshDocuments}
                />
            </div>

            <DocumentsModal
                open={showDocsModal}
                onClose={() => setShowDocsModal(false)}
                documents={chatDocuments}
                onDelete={deleteDocument}
            />

            <AlertToast />

        </div>
    );
}
