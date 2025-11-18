import { Folder, UploadCloud, FileText, MessageCircle } from "lucide-react";
import UploadDocument from "./UploadDocument";
import DocumentsList from "./DocumentsList";

export default function Sidebar({ theme }) {
    return (
        <aside
            className="
                w-72 min-h-screen 
                border-r 
                bg-white dark:bg-[#111] 
                text-black dark:text-gray-200
                flex flex-col gap-6 
                px-6 py-8
                shadow-sm
            "
        >
            <h1 className="text-3xl font-bold mb-2">
                Asistente
            </h1>

            {/* Tarjeta de Chats Previos */}
            <div
                className="
                    w-full p-5 rounded-2xl border
                    bg-white dark:bg-[#1f1f1f]
                    border-gray-200 dark:border-white/10
                    shadow-sm
                "
            >
                <h2 className="flex items-center gap-2 text-lg font-semibold 
                                text-gray-800 dark:text-gray-100">
                    💬 Chats Previos
                </h2>

                <p className="text-gray-500 dark:text-gray-400 mt-2">
                    No existen chats registrados.
                </p>
            </div>
        </aside>
    );
}
