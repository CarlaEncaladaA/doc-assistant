import { createPortal } from "react-dom";
import { X } from "lucide-react";

export default function ModalPDF({ open, onClose, children }) {
    if (!open) return null;

    return createPortal(
        <div
            className="
                fixed inset-0 z-[9999]
                bg-black/40 backdrop-blur-sm
                flex items-center justify-center
                animate-fadeIn
            "
        >
            <div
                className="
                    w-[420px] p-6 rounded-2xl relative
                    animate-scaleIn
                "
                style={{
                    background: "var(--bg-soft)",
                    color: "var(--text)",
                    border: "1px solid var(--border-soft)",
                    boxShadow: "var(--shadow-soft)",
                    backdropFilter: "blur(12px)",
                }}
            >
                {/* BOTÓN X */}
                <button
                    onClick={onClose}
                    className="absolute top-3 right-3 hover:opacity-80 transition"
                    style={{ color: "var(--text-soft)" }}
                >
                    <X size={22} />
                </button>

                {/* CONTENIDO */}
                {children}
            </div>
        </div>,
        document.body
    );
}