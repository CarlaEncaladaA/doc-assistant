import { Folder, UploadCloud, FileText, MessageCircle } from "lucide-react";
import UploadDocument from "./UploadDocument";
import DocumentsList from "./DocumentsList";

export default function Sidebar() {
    return (
        <div className="w-72 bg-[#161616] border-r border-white/10 p-6 hidden md:flex flex-col">

        <h1 className="text-xl font-semibold text-gray-200 mb-6">
            Asistente
        </h1>

        {/* CHATS PREVIOS */}
        <div className="backdrop-blur-lg bg-white/5 border border-white/10 rounded-2xl p-4 shadow-lg">
            <h2 className="text-lg font-semibold flex items-center gap-2 text-gray-200 mb-2">
            <span>💬</span> Chats Previos
            </h2>

            <p className="text-gray-400 text-sm">
            No existen chats registrados.
            </p>
        </div>

        </div>
    );
}
