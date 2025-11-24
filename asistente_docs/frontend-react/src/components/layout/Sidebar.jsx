import { MessageSquarePlus, Settings, MessageCircle, Layers } from "lucide-react";

export default function Sidebar({
    onNewChat,
    onOpenWorkspace,
    onOpenSettings,
    activeView = "chat",
    }) {
    const btnBase =
        "w-full flex items-center gap-2 px-4 py-2 rounded-xl transition text-sm font-medium shadow-sm hover:opacity-90";

    return (
        <aside
        className="w-72 min-h-screen flex flex-col px-6 py-8"
        style={{
            background: "var(--bg-sidebar)",
            color: "var(--text)",
            borderRight: "1px solid var(--border-soft)",
            boxShadow: "var(--shadow-soft)",
        }}
        >
        <h1 className="text-2xl font-bold mb-10 tracking-tight">
            Asistente de
            <br />
            Documentos
        </h1>

        {/* Nuevo Chat */}
        <button
            onClick={onNewChat}
            className={`${btnBase} mb-3 ${
            activeView === "chat" ? "ring-2 ring-offset-2" : ""
            }`}
            style={{
            background: "var(--bg-soft)",
            border: "1px solid var(--border-soft)",
            ringColor: "var(--accent)",
            }}
            title="Crea un nuevo chat para consultar tus PDFs."
        >
            <MessageSquarePlus size={18} />
            Nuevo Chat
        </button>

        {/* Workspace */}
        <button
            onClick={onOpenWorkspace}
            className={`${btnBase} mb-6 ${
            activeView === "workspace" ? "ring-2 ring-offset-2" : ""
            }`}
            style={{
            background: "var(--bg-soft)",
            border: "1px solid var(--border-soft)",
            ringColor: "var(--accent)",
            }}
            title="Gestiona varios PDFs en paralelo y realiza consultas inteligentes en un solo lugar."
        >
            <Layers size={18} />
            Workspace de Documentos
        </button>

        {/* Chats registrados */}
        <div
            className="mt-2 rounded-2xl p-4 flex-1"
            style={{
            background: "var(--bg-soft)",
            border: "1px solid var(--border-soft)",
            }}
        >
            <h2 className="text-sm font-semibold mb-2 flex items-center gap-2">
            <MessageCircle size={16} />
            Chats registrados
            </h2>
            <p className="text-xs opacity-70" style={{ color: "var(--text-soft)" }}>
            Aquí aparecerán tus chats guardados.
            </p>
        </div>

        {/* Configuración */}
        <button
            onClick={onOpenSettings}
            className={`${btnBase} mt-6`}
            style={{
            background: "var(--bg-soft)",
            border: "1px solid var(--border-soft)",
            }}
            title="Cambia modelo, tema y ajustes del sistema."
        >
            <Settings size={18} />
            Configuración
        </button>
        </aside>
    );
}