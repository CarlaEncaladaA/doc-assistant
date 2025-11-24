import React from "react";
import { createPortal } from "react-dom";
import { X } from "lucide-react";

export default function ConnectFolderModal({ isOpen, onClose }) {
    if (!isOpen) return null;

    return createPortal(
        <div
        className="
            fixed inset-0 z-[9999]
            flex items-center justify-center
            bg-black/40 backdrop-blur-sm
        "
        >
        {/* Modal */}
        <div
            className="bg-[var(--bg-soft)] rounded-2xl shadow-lg p-6 w-[420px]"
            style={{ border: "1px solid var(--border-soft)" }}
        >
            {/* Header */}
            <div className="flex items-center justify-between mb-4">
            <h2 className="text-lg font-semibold">Conectar carpeta</h2>
            <button
                onClick={onClose}
                className="p-1 rounded-md hover:bg-gray-200 dark:hover:bg-gray-700 transition"
            >
                <X size={20} />
            </button>
            </div>

            {/* Body */}
            <p className="text-sm mb-4" style={{ color: "var(--text-soft)" }}>
            Próximamente podrás conectar este chat a una carpeta del servidor que contenga múltiples PDFs ya listos para ser procesados.
            </p>

            <p className="text-sm font-medium mb-2">Esta función permitirá:</p>

            <ul className="text-sm space-y-2" style={{ color: "var(--text-soft)" }}>
            <li>• Escanear automáticamente cientos de PDFs.</li>
            <li>• Cargar toda la colección a FAISS global.</li>
            <li>• Consultar directamente todo el repositorio.</li>
            </ul>

            {/* Footer */}
            <div className="mt-6 flex justify-end">
            <button
                onClick={onClose}
                className="px-4 py-2 rounded-xl text-sm font-medium bg-[var(--accent)] text-white"
            >
                Entendido
            </button>
            </div>
        </div>
        </div>,
        document.body
    );
}