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
                    w-[420px] p-6 rounded-2xl shadow-2xl relative
                    bg-white/90 text-gray-900
                    dark:bg-[#1a1a1a]/90 dark:text-gray-200
                    border border-white/20 dark:border-white/10
                    backdrop-blur-xl animate-scaleIn
                "
            >
                <button
                    onClick={onClose}
                    className="absolute top-3 right-3 text-gray-500 hover:text-black dark:hover:text-white"
                >
                    <X size={22} />
                </button>

                {children}
            </div>
        </div>,
        document.body
    );
}
