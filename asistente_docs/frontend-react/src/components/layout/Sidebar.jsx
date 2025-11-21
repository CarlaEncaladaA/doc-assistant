import { MessageSquarePlus, Settings, MessageCircle } from "lucide-react";

export default function Sidebar({ onNewChat, onOpenSettings }) {
    return (
        <aside
            className="
                w-72 min-h-screen
                flex flex-col
                px-6 py-8
            "
            style={{
                background: "var(--bg-sidebar)",
                color: "var(--text)",
                borderRight: "1px solid var(--border-soft)",
                boxShadow: "var(--shadow-soft)",
            }}
        >
            {/* TÍTULO */}
            <h1 className="text-center text-2xl font-bold mb-6 tracking-tight">
                Asistente de Documentos
            </h1>

            {/* NUEVO CHAT */}
            <button
                onClick={onNewChat}
                className="
                    w-full flex items-center gap-2 px-4 py-2
                    rounded-xl transition text-sm font-medium shadow-sm
                    hover:opacity-90
                "
                style={{
                    background: "var(--bg-soft)",
                    border: "1px solid var(--border-soft)",
                }}
            >
                <MessageSquarePlus size={18} />
                Nuevo Chat
            </button>

            {/* CHATS PREVIOS */}
            <div
                className="
                    w-full mt-6 p-5 rounded-2xl shadow-sm
                "
                style={{
                    background: "var(--bg-soft)",
                    border: "1px solid var(--border-soft)",
                }}
            >
                <h2 className="flex items-center gap-2 text-lg font-semibold">
                    <MessageCircle size={18} />
                    Chats Previos
                </h2>

                <p className="text-[var(--text-soft)] mt-2 text-sm">
                    No hay chats registrados.
                </p>
            </div>

            {/* EMPUJA CONFIGURACIÓN AL FINAL */}
            <div className="flex-1" />

            {/* CONFIGURACIÓN ABAJO */}
            <button
                onClick={onOpenSettings}
                className="
                    w-full flex items-center gap-2 px-4 py-2
                    rounded-xl transition text-sm font-medium shadow-sm
                    hover:opacity-90
                "
                style={{
                    background: "var(--bg-soft)",
                    border: "1px solid var(--border-soft)",
                }}
            >
                <Settings size={18} />
                Configuración
            </button>
        </aside>
    );
}