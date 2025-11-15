import { X, FileText } from "lucide-react";

export default function DocumentModal({ doc, onClose }) {
    return (
        <div className="fixed inset-0 bg-black/40 backdrop-blur-sm 
        flex justify-center items-center z-50 p-4 animate-fade">

        <div className="
            bg-white dark:bg-gray-800 rounded-2xl shadow-xl p-6 w-full 
            max-w-lg animate-slide-up
        ">
            {/* HEADER */}
            <div className="flex items-center justify-between mb-4">
            <h3 className="text-xl font-semibold flex items-center gap-2">
                <FileText className="w-6 h-6 text-purple-700" />
                {doc.filename}
            </h3>

            <button
                onClick={onClose}
                className="text-gray-500 hover:text-red-500 transition"
            >
                <X className="w-6 h-6" />
            </button>
            </div>

            {/* INFO */}
            <p><strong>ID:</strong> {doc.id}</p>
            <p><strong>Páginas:</strong> {doc.pages}</p>
            <p><strong>Estado:</strong> {doc.status}</p>
        </div>
        </div>
    );
}
