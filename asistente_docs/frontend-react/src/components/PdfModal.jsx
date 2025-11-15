import { useState } from "react";

const API_BASE = "http://localhost:8000";

export default function PdfModal({ onClose, onUploaded }) {
    const [file, setFile] = useState(null);
    const [uploading, setUploading] = useState(false);

    const upload = async () => {
        if (!file) return;

        setUploading(true);
        const formData = new FormData();
        formData.append("file", file);

        const res = await fetch(`${API_BASE}/upload`, {
        method: "POST",
        body: formData,
        });

        const data = await res.json();
        setUploading(false);
        onUploaded(data);
        onClose();
    };

    return (
        <div className="fixed inset-0 bg-black/50 backdrop-blur-lg flex items-center justify-center z-50 animate-fadeIn">
        <div className="bg-[#1a1a1a]/90 backdrop-blur-xl border border-white/10 shadow-2xl rounded-2xl p-6 w-[420px]">

            <h2 className="text-xl font-semibold mb-4 text-gray-200">Agregar PDF</h2>

            <input
            type="file"
            accept="application/pdf"
            onChange={(e) => setFile(e.target.files[0])}
            className="mb-4 text-gray-300"
            />

            <button
            onClick={upload}
            disabled={uploading}
            className="w-full bg-white/10 hover:bg-white/20 py-2 rounded-lg text-gray-200 mb-3"
            >
            {uploading ? "Subiendo..." : "Cargar Documento"}
            </button>

            <button
            onClick={onClose}
            className="w-full bg-red-500/20 hover:bg-red-500/30 py-2 rounded-lg text-red-300"
            >
            Cancelar
            </button>

        </div>
        </div>
    );
}
