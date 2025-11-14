import { useState } from "react";

const API_BASE = "http://localhost:8000";

export default function QueryBox() {
    const [question, setQuestion] = useState("");
    const [response, setResponse] = useState(null);

    const ask = async () => {
        if (!question.trim()) return;

        setResponse("Procesando consulta...");

        const res = await fetch(`${API_BASE}/query`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ question }),
        });

    const data = await res.json();

    if (res.ok) setResponse(data.answer);
    else setResponse("Error al procesar la consulta");
    };

    return (
        <section className="bg-white p-6 rounded-xl shadow border mb-6">
            <h2 className="text-lg font-semibold mb-4">❓ Hacer Consulta</h2>

            <textarea
                className="w-full border rounded-lg p-3 mb-4"
                rows="3"
                placeholder="Escribe tu pregunta..."
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
            ></textarea>

            <button
                onClick={ask}
                className="px-4 py-2 bg-purple-600 text-white rounded-lg hover:bg-purple-700"
            >
                Consultar
            </button>

            {response && (
                <p className="mt-4 p-3 bg-gray-50 border rounded">{response}</p>
            )}
        </section>
    );
}
