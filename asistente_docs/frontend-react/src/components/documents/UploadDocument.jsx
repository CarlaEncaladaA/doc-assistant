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
            {/* Label + input "card" */}
            <div
                className="rounded-2xl border p-4"
                style={{
                    background: "var(--bg-main, #fff)",
                    borderColor: "var(--border-soft)",
                }}
            >

                <input
                    type="file"
                    accept="application/pdf"
                    onChange={handleSelect}
                    className="
                        w-full rounded-xl px-3 py-2 text-sm
                        border outline-none
                        file:mr-3 file:px-3 file:py-2 file:rounded-lg
                        file:border-0 file:text-sm file:font-semibold
                        file:cursor-pointer
                    "
                    style={{
                        background: "var(--bg-main, #fff)",
                        color: "var(--text-main)",
                        borderColor: "var(--border-soft)",
                    }}
                />

                <p className="mt-2 text-xs text-center" style={{ color: "var(--text-soft)" }}>
                    Solo .pdf
                </p>

            </div>

            {/* Botón cargar */}
            <button
                type="submit"
                disabled={!selectedFile}
                className="
                    w-full px-4 py-2 rounded-xl text-sm font-semibold
                    inline-flex items-center justify-center gap-2
                    transition
                    disabled:opacity-60 disabled:cursor-not-allowed
                "
                style={{
                    background: "var(--accent)",
                    color: "#fff",
                }}
            >
                Añadir
            </button>
        </form>
    );

}