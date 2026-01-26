/* eslint-disable react-hooks/set-state-in-effect */
import { useEffect, useState } from "react";
import { FileText } from "lucide-react";
import { useApi } from "../../hooks/useApi";

export default function DocumentsList() {
    const { listAllDocuments } = useApi();
    const [docs, setDocs] = useState([]);

    const loadDocs = async () => {
        try {
            const data = await listAllDocuments();
            setDocs(data || []);
        } catch (error) {
            console.error("Error loading documents:", error);
            setDocs([]);
        }
    };

    useEffect(() => {
        loadDocs();
    }, [listAllDocuments]);

    return (
        <div>
        <button
            onClick={loadDocs}
            className="px-2 py-1 mb-3 text-xs text-white bg-purple-600 rounded-lg hover:bg-purple-700"
        >
            Actualizar
        </button>

        <div className="grid gap-3">
            {docs.map(doc => (
            <div
                key={doc.id}
                className="p-3 transition border rounded-lg shadow-md bg-white/10 border-white/10 hover:bg-white/20"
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
