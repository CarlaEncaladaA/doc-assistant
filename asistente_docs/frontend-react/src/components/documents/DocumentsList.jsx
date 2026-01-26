import { useEffect, useState } from "react";
import { FileText } from "lucide-react";

/*const API_BASE = "http://localhost:8000";*/
const API_BASE = import.meta.env.VITE_API_URL || "http://localhost:8000";

export default function DocumentsList() {
    const [docs, setDocs] = useState([]);

    const loadDocs = () => {
        fetch(`${API_BASE}/documents`)
        .then(res => res.json())
        .then(data => setDocs(data || []));
    };

    useEffect(loadDocs, []);

    return (
        <div>
        <button
            onClick={loadDocs}
            className="text-xs mb-3 px-2 py-1 bg-purple-600 hover:bg-purple-700 text-white rounded-lg"
        >
            Actualizar
        </button>

        <div className="grid gap-3">
            {docs.map(doc => (
            <div
                key={doc.id}
                className="p-3 rounded-lg bg-white/10 border border-white/10 shadow-md hover:bg-white/20 transition"
            >
                <div className="flex items-center gap-2 mb-1">
                <FileText size={16} className="text-purple-300" />
                <p className="text-sm font-medium">{doc.filename}</p>
                </div>

                <p className="text-xs text-gray-400">ID: {doc.id}</p>
                <p className="text-xs text-gray-400">Páginas: {doc.pages}</p>
            </div>
            ))}
        </div>
        </div>
    );
}
