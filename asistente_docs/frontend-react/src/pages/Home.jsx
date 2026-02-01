/* eslint-disable react-hooks/exhaustive-deps */
// frontend-react/src/pages/Home.jsx

/**
 * Home Component - ALL BUGS FIXED
 * 
 * ✅ Bug A: Mensajes sin docs aparecen inmediatamente y persisten al cambiar chat
 * ✅ Bug #1: Recupera y muestra sources guardadas en MongoDB
 */

import { useEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";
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

    const effectiveChatId = chatId || initialChatId || null;

    const messagesEndRef = useRef(null);
    const creatingRef = useRef(null);
    const hasInteractedRef = useRef(false);

    const loadSeqRef = useRef(0);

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


    const ensureChat = async ({ source, firstText, navigateOnCreate = false } = {}) => {
        if (chatId || initialChatId) return chatId || initialChatId;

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

            // Establecer chatId
            flushSync(() => {
                setChatId(newId);
            });

            // Notificar que el sidebar debe actualizarse
            if (onChatUpdated) onChatUpdated();

            await new Promise(resolve => setTimeout(resolve, 50));
            
            if (onChatUpdated) onChatUpdated();

            // Solo navegar si navigateOnCreate es true
            if (navigateOnCreate && onChatCreated) {
                onChatCreated(newId);
            }

            return newId;
        })().finally(() => {
            creatingRef.current = null;
            setIsCreatingChat(false);
        });

        return creatingRef.current;
    };

    const loadExistingChat = async (id, seq) => {
        try {
        const res = await fetch(`${API_BASE}/chats/${id}`);
        if (!res.ok) {
            console.error("No se pudo cargar el chat:", res.status, res.statusText);
            
            flushSync(() => {
                setMessages([{
                    type: "error",
                    text: `Error al cargar el chat (HTTP ${res.status}). Es posible que el chat no exista o haya un problema de conexión.`
                }]);
            });
            
            hasInteractedRef.current = true;
            setIsCreatingChat(false);
            return;
        }

        const chat = await res.json();

        if (loadSeqRef.current !== seq) return;

        setChatId(chat.id);
        setIsCreatingChat(false);

        // ✅ FIX Bug #1: Procesar mensajes y recuperar sources guardadas
        const processedMessages = [];
        (chat.messages || []).forEach(msg => {
            // Mensaje del usuario
            processedMessages.push({ 
                type: msg.type, 
                text: msg.text 
            });
            
            // Respuesta del AI con sources (si existen)
            if (msg.ai_text) {
                processedMessages.push({ 
                    type: "ai", 
                    text: msg.ai_text,
                    sources: msg.sources || []  // ✅ Recuperar sources de MongoDB
                });
            }
        });

        setMessages((prev) => {
            if (prev && prev.length > 0) {
                return [...processedMessages, ...prev];
            }
            return processedMessages;
        });

        hasInteractedRef.current = hasInteractedRef.current || processedMessages.length > 0;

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

    const createNewChat = async () => {
        const newId = crypto.randomUUID();
        setChatId(newId);
        setMessages([]);
        setChatDocuments([]);
        setIsCreatingChat(false);

        if (onChatCreated) onChatCreated(newId);
        
        return newId;
    };

    // ✅ FIX Bug A: Mapa para persistir mensajes locales por ruta
    const localMessagesMapRef = useRef(new Map());
    
    useEffect(() => {
        const seq = ++loadSeqRef.current;

        // ✅ FIX Bug A: Al cambiar de chat, guardar mensajes actuales si son locales
        const currentPath = initialChatId || "new";
        const previousMessages = messages.filter(m => m.type === "user" || m.type === "error");
        
        if (previousMessages.length > 0 && !initialChatId) {
            // Guardar mensajes de /new antes de cambiar
            localMessagesMapRef.current.set("new", previousMessages);
        }
        
        // ✅ FIX Bug A: Restaurar mensajes locales si existen para esta ruta
        const savedLocalMessages = localMessagesMapRef.current.get(currentPath);
        if (savedLocalMessages) {
            setMessages(savedLocalMessages);
            hasInteractedRef.current = true;
        } else {
            setMessages([]);
            hasInteractedRef.current = false;
        }
        
        setIsTyping(false);
        setChatDocuments([]);
        creatingRef.current = null;

        const init = async () => {
            if (initialChatId) {
                setChatId(initialChatId);
                await loadExistingChat(initialChatId, seq);
            } else {
                setChatId(null);
            }
        };

        init();
    }, [initialChatId]);

    const addMessage = (type, text, { triggerChatUpdated = false, sources = null } = {}) => {
        setMessages((prev) => {
            const next = [...prev, { type, text, sources }];

            if (!hasInteractedRef.current && triggerChatUpdated) {
                hasInteractedRef.current = true;
                flushSync(() => {
                    if (onChatUpdated) onChatUpdated();
                });
                setTimeout(() => {
                    if (onChatUpdated) onChatUpdated();
                }, 100);
            }

            return next;
        });
    };

    const handleUserQuestion = async (payload) => {
        if (!payload || typeof payload !== "object" || !("type" in payload)) return;

        // ✅ FIX Bug A: Mensajes locales se persisten en el mapa
        const isLocalMessage = payload.local === true;

        if (!isLocalMessage && payload.chatId && payload.chatId !== chatId) {
            setChatId(payload.chatId);
        }

        const { type, text, sources } = payload;

        const firstInteraction = !hasInteractedRef.current;

        switch (type) {
            case "user":
                // ✅ FIX Bug A: Usar flushSync para forzar renderizado inmediato
                flushSync(() => {
                    addMessage("user", text, { triggerChatUpdated: !isLocalMessage && firstInteraction });
                });
                
                // ✅ FIX Bug A: Persistir mensajes locales inmediatamente
                if (isLocalMessage) {
                    const currentPath = "new";
                    const currentMessages = [...messages, { type: "user", text }];
                    localMessagesMapRef.current.set(currentPath, currentMessages);
                }
                
                if (!isLocalMessage) setIsTyping(true);
                break;

            case "document":
                flushSync(() => {
                    addMessage("document", text, { triggerChatUpdated: !isLocalMessage && firstInteraction });
                });
                break;

            case "ai":
                flushSync(() => {
                    setMessages((prev) => {
                        const last = prev[prev.length - 1];
                        const nextText = text || "Sin respuesta";

                        if (last && last.type === "ai") {
                            return [...prev.slice(0, -1), { ...last, text: nextText, sources }];
                        }
                        return [...prev, { type: "ai", text: nextText, sources }];
                    });
                });
                if (!payload.streaming) setIsTyping(false);
                break;

            case "error":
            case "system":
                flushSync(() => {
                    addMessage(type === "system" ? "ai" : type, text, { 
                        triggerChatUpdated: !isLocalMessage && firstInteraction 
                    });
                });
                
                // ✅ FIX Bug A: Persistir errores locales
                if (isLocalMessage) {
                    const currentPath = "new";
                    const currentMessages = [...messages, { type, text }];
                    localMessagesMapRef.current.set(currentPath, currentMessages);
                }
                
                setIsTyping(false);
                break;

            default:
                flushSync(() => {
                    addMessage(payload.type || "system", text ?? "", { 
                        triggerChatUpdated: !isLocalMessage && firstInteraction,
                        sources
                    });
                });
                setIsTyping(false);
                break;
        }
    };

    const refreshDocuments = async () => {
        if (!effectiveChatId) return;

        try {
            const res = await fetch(`${API_BASE}/chats/${effectiveChatId}/documents`);
            if (!res.ok) return;

            const data = await res.json();
            setChatDocuments(data.documents || []);
        } catch (err) {
            console.error("Error refrescando documentos del chat", err);
        }
    };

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
                        <ChatMessage 
                            key={idx} 
                            type={m.type} 
                            text={m.text}
                            sources={m.sources}
                        />
                    ))}

                    {isTyping && <TypingIndicator />}

                    <div ref={messagesEndRef} />
                </ChatTransitionWrapper>
            </main>

            <footer className="px-6 pb-6 pt-3 border-t border-[var(--border-soft)]">
                <QueryBox
                    onSend={handleUserQuestion}
                    chatId={effectiveChatId}
                    disabled={isCreatingChat}
                    onDocumentsUpdated={refreshDocuments}
                    ensureChat={ensureChat}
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
