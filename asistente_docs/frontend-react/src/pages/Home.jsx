import { useEffect, useRef, useState } from "react";
import ChatMessage from "../components/ChatMessage";
import QueryBox from "../components/QueryBox";
import TypingIndicator from "../components/TypingIndicator";
import ChatTransitionWrapper from "../components/ChatTransitionWrapper";
import { Settings } from "lucide-react";

export default function Home({ theme, onToggleTheme }) {
    const [messages, setMessages] = useState([]);
    const [isTyping, setIsTyping] = useState(false);
    const [showConfig, setShowConfig] = useState(false);

    const scrollRef = useRef(null);
    const [autoScroll, setAutoScroll] = useState(true);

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
        const bottom =
            el.scrollTop + el.clientHeight >= el.scrollHeight - 50;
        setAutoScroll(bottom);
    };

    useEffect(() => {
        if (autoScroll) {
            scrollRef.current?.scrollTo({
                top: scrollRef.current.scrollHeight,
                behavior: "smooth",
            });
        }
    }, [messages, isTyping]);

    return (
        <div className="
            h-full w-full flex flex-col relative overflow-hidden
            bg-[#F5F7FA] text-gray-900
            dark:bg-[#0f0f0f] dark:text-gray-200
            transition-all
        "
            style={{ background: "var(--bg)", color: "var(--text)" }}
        >

            {/* CONFIG / HEADER */}
            <div className="absolute top-3 right-6 flex items-center gap-3 z-20">

                <div className="relative">
                    <button
                        onClick={() => setShowConfig(prev => !prev)}
                        className="text-gray-600 dark:text-gray-300 hover:text-black dark:hover:text-white transition"
                    >
                        <Settings size={22} />
                    </button>

                    {showConfig && (
                        <div
                            className="absolute right-0 mt-2 w-60 rounded-lg shadow-xl p-4 text-sm space-y-3"
                            style={{
                                background: "var(--bg-soft)",
                                border: "1px solid var(--border)",
                                color: "var(--text)"
                            }}
                        >
                            <p className="font-semibold text-gray-700 dark:text-gray-300">
                                Opciones
                            </p>
                            <hr className="border-gray-300 dark:border-white/10" />

                            {/* CAMBIAR TEMA */}
                            <button
                                onClick={onToggleTheme}
                                className="w-full text-left px-2 py-2 rounded-md 
                                            transition bg-[var(--input-bg)] text-[var(--text)]
                                            hover:opacity-80"
                            >
                                {theme === "dark"
                                    ? "Cambiar a modo Claro"
                                    : "Cambiar a modo Oscuro"}
                            </button>

                            {/* OPCIONES EXTRA */}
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

            {/* MENSAJE DE BIENVENIDA */}
            {messages.length === 0 && (
                <h1 className="text-3xl px-8 pt-20 text-[var(--text)]">
                    ¡Hola! ¿En qué debemos profundizar hoy?
                </h1>
            )}

            {/* MENSAJES */}
            <ChatTransitionWrapper keyId="chat">
                <div
                    ref={scrollRef}
                    onScroll={handleScroll}
                    className="
                    flex-1 overflow-y-auto px-8 py-6 space-y-4 mt-20 
                    bg-[#F5F7FA] text-gray-900 
                    dark:bg-[#121212] dark:text-gray-300
                    transition-all
                    "
                    style={{
                        background: "var(--bg)",
                        color: "var(--text)"
                    }}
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

            {/* INPUT INFERIOR */}
            <div
                className="w-full px-6 py-4 border-t backdrop-blur-md mt-auto"
                style={{
                    background: "var(--bg-soft)",
                    borderColor: "var(--border)"
                }}
            >
                <QueryBox onSend={addMessage} />
            </div>
        </div>
    );
}
