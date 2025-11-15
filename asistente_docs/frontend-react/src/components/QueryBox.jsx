import { useState, useEffect, useRef } from "react";
import { Plus, Send } from "lucide-react";
import UploadDocument from "./UploadDocument";

const API_BASE = "http://localhost:8000";

export default function QueryBox() {
    const [question, setQuestion] = useState("");
    const [messages, setMessages] = useState([]);
    const [isLoading, setIsLoading] = useState(false);
    const [showUpload, setShowUpload] = useState(false);
    const scrollRef = useRef(null);

    const sendQuestion = async (e) => {
        e?.preventDefault();

        if (!question.trim()) return;

        const userMsg = {
        id: Date.now(),
        role: "user",
        content: question,
        };

        setMessages((prev) => [...prev, userMsg]);
        setQuestion("");
        setIsLoading(true);

        try {
        const res = await fetch(`${API_BASE}/query`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ question }),
        });

        const data = await res.json();

        const assistantMsg = {
            id: Date.now() + 1,
            role: "assistant",
            content: data.answer || "No hay respuesta disponible.",
        };

        setMessages((prev) => [...prev, assistantMsg]);
        } catch (err) {
        setMessages((prev) => [
            ...prev,
            {
            id: Date.now() + 2,
            role: "assistant",
            content: "Error procesando la consulta.",
            },
        ]);
        }
        setIsLoading(false);
    };

    useEffect(() => {
        if (scrollRef.current) {
        scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
        }
    }, [messages, isLoading]);

    return (
        <div className="w-full max-w-3xl flex flex-col gap-6">

        {/* TITULO TIPO COPILOT */}
        <h1 className="text-3xl font-semibold text-gray-200 mt-6">
            ¡Hola! ¿En qué debemos profundizar hoy?
        </h1>

        {/* AREA DE MENSAJES */}
        <div
            ref={scrollRef}
            className="min-h-[350px] max-h-[60vh] overflow-y-auto rounded-2xl p-4 bg-[#1a1a1a] border border-[#232323] shadow-xl space-y-4"
        >
            {messages.length === 0 && (
            <p className="text-gray-500 text-sm">
                Puedes hacer una consulta o agregar un PDF con el botón “+”
            </p>
            )}

            {messages.map((msg) => (
            <div
                key={msg.id}
                className={`flex ${
                msg.role === "user" ? "justify-end" : "justify-start"
                }`}
            >
                <div
                className={`px-4 py-3 rounded-2xl max-w-[75%] text-sm shadow-lg backdrop-blur-sm border
                    ${
                    msg.role === "user"
                        ? "bg-[#2a2a2a] border-[#3a3a3a] text-gray-100"
                        : "bg-[#1f1f1f] border-[#2a2a2a] text-gray-300"
                    }`}
                >
                {msg.content}
                </div>
            </div>
            ))}

            {isLoading && (
            <div className="flex justify-start">
                <div className="px-4 py-3 rounded-2xl bg-[#1f1f1f] border border-[#2a2a2a] text-gray-400 text-sm shadow-lg">
                Procesando…
                </div>
            </div>
            )}
        </div>

        {/* INPUT INFERIOR TIPO COPILOT */}
        <form
            onSubmit={sendQuestion}
            className="flex items-center gap-3 px-4 py-3 bg-[#1a1a1a] border border-[#2a2a2a] rounded-full shadow-xl backdrop-blur-lg relative"
        >
            {/* BOTÓN + */}
            <div className="relative">
            <button
                type="button"
                onClick={() => setShowUpload((prev) => !prev)}
                className="w-8 h-8 flex items-center justify-center rounded-full border border-[#2e2e2e] hover:bg-[#2a2a2a] transition-colors"
            >
                <Plus size={18} />
            </button>

            {showUpload && (
                <div className="absolute bottom-12 left-0 w-72 bg-[#151515] border border-[#2a2a2a] rounded-xl shadow-2xl p-3 z-50">
                <p className="text-xs text-gray-400 mb-2">Agregar PDF</p>
                <UploadDocument />
                </div>
            )}
            </div>

            {/* INPUT */}
            <input
            type="text"
            className="flex-1 bg-transparent outline-none text-gray-200 placeholder-gray-500 text-sm"
            placeholder="Escribe tu mensaje aquí..."
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            />

            {/* BOTÓN CONSULTAR */}
            <button
            type="submit"
            disabled={isLoading || !question.trim()}
            className="px-4 py-1.5 rounded-full bg-white text-black text-sm hover:bg-gray-200 active:scale-95 transition-all disabled:opacity-40 disabled:cursor-not-allowed"
            >
            <Send size={16} />
            </button>
        </form>
        </div>
    );
}