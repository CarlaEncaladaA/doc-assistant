import { useEffect, useRef, useState } from "react";
import { Settings } from "lucide-react";
import MessageBubble from "./MessageBubble";
import ChatInput from "./ChatInput";
import PdfModal from "./PdfModal";

const API_BASE = "http://localhost:8000";

export default function ChatPanel({ messages, addMessage }) {
    const [showPdfModal, setShowPdfModal] = useState(false);
    const [showSettings, setShowSettings] = useState(false);

    const containerRef = useRef(null);

    useEffect(() => {
        if (containerRef.current) {
        containerRef.current.scrollTop = containerRef.current.scrollHeight;
        }
    }, [messages]);

    const sendMessage = async (text) => {
        addMessage({ type: "user", text });

        const res = await fetch(`${API_BASE}/query`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: text }),
        });

        const data = await res.json();
        addMessage({ type: "bot", text: data.answer });
    };

    const addPdfBubble = (fileInfo) => {
        addMessage({
        type: "pdf",
        text: `Documento cargado: ${fileInfo.filename}`,
        });
    };

    return (
        <>
        {showPdfModal && (
            <PdfModal
            onClose={() => setShowPdfModal(false)}
            onUploaded={addPdfBubble}
            />
        )}

        {/* HEADER DEL CHAT (invisible pero con icono settings) */}
        <div className="flex justify-end px-6 pt-4 relative">

            <button onClick={() => setShowSettings(!showSettings)}
            className="p-2 rounded-lg hover:bg-white/10 transition"
            >
            <Settings className="text-gray-300 w-6 h-6" />
            </button>

            {showSettings && (
            <div className="absolute top-14 right-6 bg-[#1a1a1a] backdrop-blur-lg border border-white/10 shadow-xl rounded-xl p-4 w-60">
                <p className="text-gray-300 text-sm">⚙ Conexión con PDFs (próximamente)</p>
            </div>
            )}

        </div>

        {/* CHAT */}
        <div className="flex-1 overflow-y-auto p-6 space-y-4" ref={containerRef}>

            {messages.map((msg, i) => (
            <MessageBubble key={i} msg={msg} />
            ))}

            {/* TEXTO DE BIENVENIDA ABAJO */}
            {messages.length === 0 && (
            <div className="text-center mt-6 text-gray-400 text-xl">
                ¡Hola! ¿En qué debemos profundizar hoy?
            </div>
            )}
        </div>

        <ChatInput
            onSend={sendMessage}
            onAddPdf={() => setShowPdfModal(true)}
        />
        </>
    );
}