import { X, FileText } from "lucide-react";

export default function DocumentsModal({ open, onClose, documents }) {
    if (!open) return null;

    return (
        <div className="fixed inset-0 bg-black/40 backdrop-blur-sm 
            flex justify-center items-center z-50 p-4 animate-fade">

            <div className="
                bg-white dark:bg-[#1a1a1a] rounded-2xl shadow-xl 
                w-full max-w-md p-6 animate-scaleIn
            ">
                {/* HEADER */}
                <div className="flex justify-between items-center mb-4">
                    <h2 className="text-xl font-semibold flex items-center gap-2">
                        📁 Documentos cargados
                    </h2>

                    <button onClick={onClose} className="hover:text-red-500 transition">
                        <X size={22} />
                    </button>
                </div>

                {/* LISTA */}
                {documents.length === 0 ? (
                    <p className="text-gray-500 text-sm">No se han cargado documentos en este chat.</p>
                ) : (
                    <ul className="space-y-3">
                        {documents.map((doc) => (
                            <li key={doc.id}
                                className="flex items-center justify-between gap-3 
                                    bg-white/10 dark:bg-[#222] border border-white/10 
                                    rounded-lg p-3 animate-fadeIn">

                                {/* INFO DOCUMENTO */}
                                <div className="flex items-center gap-3">
                                    <FileText className="text-purple-400 w-5 h-5" />

                                    <div className="flex flex-col">
                                        <span className="font-medium">{doc.filename}</span>
                                        <span className="text-xs text-gray-400">
                                            {doc.num_chunks} chunks — {doc.total_chars} chars
                                        </span>
                                    </div>
                                </div>

                                {/* BOTÓN ELIMINAR */}
                                <button
                                    onClick={() => onDelete(doc.id)}
                                    className="text-red-500 hover:text-red-700 text-sm"
                                >
                                    Eliminar
                                </button>
                            </li>
                        ))}
                    </ul>
                )}
            </div>
        </div>
    );
}
