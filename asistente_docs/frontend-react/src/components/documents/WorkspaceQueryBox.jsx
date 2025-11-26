// src/components/documents/WorkspaceQueryBox.jsx
import { useState } from "react";
import { Send } from "lucide-react";

const API_BASE = import.meta.env.VITE_API_URL;

export default function WorkspaceQueryBox({ activeDocId }) {
    const [question, setQuestion] = useState("");
    const [messages, setMessages] = useState([]);
    const [loading, setLoading] = useState(false);

    const sendQuestion = async () => {
        if (!question.trim()) return;
        if (!activeDocId) {
            setMessages((m) => [
                ...m,
                {
                    role: "ai",
                    text: "Selecciona un PDF activo antes de consultar.",
                },
            ]);
            return;
        }

        const userMsg = { role: "user", text: question };
        setMessages((m) => [...m, userMsg]);
        setQuestion("");
        setLoading(true);

        try {
            const res = await fetch(`${API_BASE}/query`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    question: userMsg.text,
                    doc_ids: [activeDocId],
                    use_global_faiss: false,
                }),
            });

            const data = await res.json();
            const aiText = data.answer || "No pude generar respuesta.";

            setMessages((m) => [
                ...m,
                {
                    role: "ai",
                    text: aiText,
                    sources: data.sources || [],
                },
            ]);
        } catch (e) {
            setMessages((m) => [
                ...m,
                { role: "ai", text: "Error consultando. Revisa backend." },
            ]);
        } finally {
            setLoading(false);
        }
    };

    const canSend = !!question.trim() && !loading;

    return (
        <div
            className="h-full flex flex-col"
            style={{
                background: "var(--bg-soft)",
                borderLeft: "1px solid var(--border-soft)",
            }}
        >
            {/* Header */}
            <div
                className="px-4 py-3 border-b"
                style={{ borderColor: "var(--border-soft)" }}
            >
                <h3 className="text-sm font-semibold">
                    Consultas del Workspace
                </h3>
                <p
                    className="text-xs mt-1"
                    style={{ color: "var(--text-soft)" }}
                >
                    Responde según el PDF activo.
                </p>
            </div>

            {/* Mensajes */}
            <div className="flex-1 overflow-auto px-4 py-3 space-y-3">
                {messages.length === 0 && (
                    <div
                        className="text-sm text-center mt-6"
                        style={{ color: "var(--text-soft)" }}
                    >
                        Escribe una pregunta sobre el PDF activo.
                    </div>
                )}

                {messages.map((m, i) => (
                    <div
                        key={i}
                        className="text-sm leading-relaxed"
                        style={{
                            background:
                                m.role === "user"
                                    ? "transparent"
                                    : "var(--bg-main)",
                            border:
                                m.role === "ai"
                                    ? `1px solid var(--border-soft)`
                                    : "none",
                            padding: m.role === "ai" ? "10px 12px" : "0",
                            borderRadius: m.role === "ai" ? "12px" : "0",
                        }}
                    >
                        <div className="font-medium mb-1">
                            {m.role === "user" ? "Tú" : "Asistente"}
                        </div>
                        <div>{m.text}</div>

                        {m.sources?.length > 0 && (
                            <div
                                className="text-xs mt-2"
                                style={{ color: "var(--text-soft)" }}
                            >
                                Fuentes: {m.sources.join(", ")}
                            </div>
                        )}
                    </div>
                ))}

                {loading && (
                    <div
                        className="text-xs"
                        style={{ color: "var(--text-soft)" }}
                    >
                        Pensando...
                    </div>
                )}
            </div>

            {/* Input */}
            <div
                className="p-3 border-t flex gap-2"
                style={{ borderColor: "var(--border-soft)" }}
            >
                <input
                    value={question}
                    onChange={(e) => setQuestion(e.target.value)}
                    onKeyDown={(e) =>
                        e.key === "Enter" && !e.shiftKey && sendQuestion()
                    }
                    placeholder="Escribe tu mensaje aquí..."
                    className="flex-1 px-3 py-2 rounded-xl text-sm outline-none"
                    style={{
                        background: "var(--bg-main)",
                        border: "1px solid var(--border-soft)",
                        color: "var(--text)",
                    }}
                />
                <button
                    onClick={sendQuestion}
                    disabled={!canSend}
                    className="
                        w-10 h-10 flex items-center justify-center rounded-full
                        transition active:scale-95
                        disabled:opacity-50 disabled:cursor-not-allowed
                    "
                    style={{
                        background: "var(--bg-soft)",
                        border: "1px solid var(--border-soft)",
                        color: "var(--text-soft)",
                    }}
                >
                    <Send size={16} />
                </button>
            </div>
        </div>
    );
}