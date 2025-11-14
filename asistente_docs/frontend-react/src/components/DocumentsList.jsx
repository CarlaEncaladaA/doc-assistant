import { useEffect, useState } from "react";

const API_BASE = "http://localhost:8000";

export default function DocumentsList() {
    const [docs, setDocs] = useState([]);

    const loadDocs = () => {
        fetch(`${API_BASE}/documents`)
            .then((res) => res.json())
            .then((data) => setDocs(data));
    };

    useEffect(() => {
        loadDocs();
    }, []);

    return (
        <section className="bg-white p-6 rounded-xl shadow border mb-6">
            <h2 className="text-lg font-semibold mb-4 flex items-center gap-2">
                <span className="text-xl">📄</span> Documentos Cargados
            </h2>

            <button
                onClick={loadDocs}
                className="mb-4 px-3 py-2 bg-blue-500 text-white rounded-lg hover:bg-blue-600"
            >
                Actualizar Lista
            </button>

            <div className="grid gap-4">
                {docs.map((doc) => (
                    <div
                        key={doc.id}
                        className="border p-4 rounded-lg bg-gray-50 shadow-sm break-words overflow-hidden"
                    >
                        {/* Nombre del archivo */}
                        <p className="font-semibold text-gray-800 break-words">
                            {doc.filename}
                        </p>

                        {/* ID */}
                        <p className="text-sm text-gray-600 mt-2">
                            <span className="font-medium">ID: </span>
                            <span className="break-all">{doc.id}</span>
                        </p>
                    </div>
                ))}
            </div>
        </section>
    );
}
