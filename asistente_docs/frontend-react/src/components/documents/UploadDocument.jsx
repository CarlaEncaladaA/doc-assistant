import { useState } from "react";

export default function UploadDocument({ onUploaded }) {
    const [selectedFile, setSelectedFile] = useState(null);

    const handleSelect = (e) => {
        const file = e.target.files?.[0];
        setSelectedFile(file || null); // Solo guarda el archivo, NO lo sube
    };

    const handleSubmit = (e) => {
        e.preventDefault();
        if (!selectedFile) return;
        onUploaded(selectedFile); // Aquí recién sube
    };

    return (
        <form onSubmit={handleSubmit} className="flex flex-col gap-4">

            {/* INPUT ARCHIVO */}
            <input
                type="file"
                accept="application/pdf"
                onChange={handleSelect}
                className="
                    w-full rounded-md px-3 py-2 text-sm
                    bg-white text-gray-900 
                    border border-gray-300

                    dark:bg-[#2a2a2a] dark:text-gray-200
                    dark:border-[#444]
                "
            />

            {/* BOTÓN CARGAR */}
            <button
                type="submit"
                disabled={!selectedFile}
                className="
                    w-full px-4 py-2 rounded-md text-white text-sm
                    bg-blue-600 hover:bg-blue-700 transition

                    disabled:bg-gray-400 disabled:cursor-not-allowed
                "
            >
                Cargar Documento
            </button>
        </form>
    );
}