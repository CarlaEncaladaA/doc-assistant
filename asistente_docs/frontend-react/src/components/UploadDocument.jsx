import { useState } from "react";

const API_BASE = "http://localhost:8000";

export default function UploadDocument() {
    const [file, setFile] = useState(null);
    const [message, setMessage] = useState("");

    const upload = async () => {
        if (!file) {
        setMessage("Por favor selecciona un PDF");
        return;
        }

    const formData = new FormData();
    formData.append("file", file);

    setMessage("Procesando documento...");

    const res = await fetch(`${API_BASE}/upload`, {
        method: "POST",
        body: formData,
    });

    const data = await res.json();

    if (res.ok) {
        setMessage(`📄 ${data.filename} cargado con éxito`);
    } else {
        setMessage("⚠️ Error al cargar");
    }
    };

    return (
    <section className="bg-white p-6 rounded-xl shadow border mb-6">
        <h2 className="text-lg font-semibold mb-4 flex items-center gap-2">
            📤 Cargar Documento PDF
        </h2>

        <input
            type="file"
            accept="application/pdf"
            className="block w-full mb-4"
            onChange={(e) => setFile(e.target.files[0])}
        />

        <button
            onClick={upload}
            className="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700"
        >
            Cargar Documento
        </button>

        {message && <p className="mt-3 text-gray-700">{message}</p>}
        </section>
    );
}
