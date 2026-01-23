// src/components/documents/WorkspaceQueryBox.jsx
import { useState, useEffect } from "react";
import { Send } from "lucide-react";

const API_BASE = import.meta.env.VITE_API_URL;

/**
 * QueryBox para el Workspace.
 * - Recibe el ID del PDF activo (activeDocId)
 * - Realiza consultas al endpoint /query usando ese doc_id
 */
export default function WorkspaceQueryBox({ activeDocId }) {
    const [question, setQuestion] = useState("");
    const [messages, setMessages] = useState([]); // {id, role: 'user'|'ai'|'error', text}
    const [loading, setLoading] = useState(false);

    // Cuando cambia el PDF activo, limpiamos el estado
    useEffect(() => {
        setMessages([]);
        setQuestion("");
    }, [activeDocId]);

    const canSend = !!activeDocId && !!question.trim() && !loading;

    const handleSend = async () => {
        const trimmed = question.trim();
        if (!trimmed || !activeDocId) return;

        const userMsg = {
        id: Date.now(),
        role: "user",
        text: trimmed,
        };

        setMessages((prev) => [...prev, userMsg]);
        setQuestion("");
        setLoading(true);

        try {
        const res = await fetch(`${API_BASE}/query`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
            question: trimmed,
            doc_ids: [activeDocId],
            use_global_faiss: false,
            }),
        });

        let data = {};
        try {
            data = await res.json();
        } catch (err) {
            console.error("Error parseando JSON de /query:", err);
        }

        if (res.ok) {
            const aiText = data.answer || "Sin respuesta generada.";
            const aiMsg = {
            id: Date.now() + 1,
            role: "ai",
            text: aiText,
            };
            setMessages((prev) => [...prev, aiMsg]);
        } else {
            const errorText =
            data.detail ||
            data.error ||
            `Error al procesar la consulta (HTTP ${res.status}).`;
            const errorMsg = {
            id: Date.now() + 1,
            role: "error",
            text: errorText,
            };
            setMessages((prev) => [...prev, errorMsg]);
        }
        } catch (err) {
        console.error("Error en fetch /query:", err);
        const errorMsg = {
            id: Date.now() + 1,
            role: "error",
            text: "No se pudo conectar al servidor.",
        };
        setMessages((prev) => [...prev, errorMsg]);
        } finally {
        setLoading(false);
        }
    };

    const handleKeyDown = (e) => {
        if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        if (canSend) {
            handleSend();
        }
        }
    };

    return (
        <div className="h-full flex flex-col">
        {/* Mensaje cuando no hay PDF activo */}
        {!activeDocId && (
            <div
            className="p-4 text-sm rounded-xl border mb-2"
            style={{
                borderColor: "var(--border-soft)",
                background: "var(--bg-soft)",
                color: "var(--text-soft)",
            }}
            >
            Selecciona un PDF en el workspace para realizar
            consultas inteligentes sobre su contenido.
            </div>
        )}

        {/* HISTORIAL DE MENSAJES */}
        <div className="flex-1 overflow-y-auto px-3 py-2 space-y-2">
            {messages.map((m) => (
            <div
                key={m.id}
                className={`px-3 py-2 rounded-xl text-sm shadow-sm ${
                m.role === "user" ? "self-end ml-10" : "self-start mr-10"
                }`}
                style={{
                background:
                    m.role === "user"
                    ? "var(--accent-soft)"
                    : m.role === "error"
                    ? "var(--error-bg)"
                    : "var(--bg-soft)",
                color:
                    m.role === "error" ? "var(--error-text)" : "var(--text)",
                }}
            >
                {m.text}
            </div>
            ))}

            {messages.length === 0 && activeDocId && (
            <p className="text-xs mt-2" style={{ color: "var(--text-soft)" }}>
                Escribe una pregunta para consultar el PDF seleccionado.
            </p>
            )}
        </div>

        {/* INPUT */}
        <div
            className="border-t mt-2 px-3 py-2 flex items-center gap-2"
            style={{ borderColor: "var(--border-soft)" }}
        >
            <textarea
            rows={2}
            className="flex-1 resize-none bg-transparent outline-none text-sm"
            placeholder={
                activeDocId
                ? "Escribe tu pregunta sobre el PDF activo..."
                : "Selecciona un PDF para habilitar las consultas..."
            }
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            onKeyDown={handleKeyDown}
            disabled={!activeDocId || loading}
            style={{ color: "var(--text)" }}
            />

            <button
            onClick={handleSend}
            disabled={!canSend}
            className="rounded-full p-2 disabled:opacity-50 disabled:cursor-not-allowed shadow-sm"
            style={{
                background: "var(--accent-primary)",
                color: "white",
            }}
            >
            <Send size={16} />
            </button>
        </div>
        </div>
    );
}