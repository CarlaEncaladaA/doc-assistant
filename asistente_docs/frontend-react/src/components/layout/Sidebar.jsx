import { useEffect, useState } from "react";
import {
    MessageSquarePlus,
    Settings,
    MessageCircle,
    Layers,
    RotateCcw,
} from "lucide-react";

const API_BASE = import.meta.env.VITE_API_URL;

export default function Sidebar({
    onNewChat,
    onOpenWorkspace,
    onOpenSettings,
    activeView = "chat",
    activeChatId,
    onSelectChat,
    chatsVersion = 0,
    }) {
    const [chats, setChats] = useState([]);
    const [loadingChats, setLoadingChats] = useState(false);
    const [error, setError] = useState(null);

    const btnBase =
        "w-full flex items-center gap-2 px-4 py-2 rounded-xl transition text-sm font-medium shadow-sm hover:opacity-90";

    const loadChats = async () => {
        try {
        setLoadingChats(true);
        setError(null);
        const res = await fetch(`${API_BASE}/chats`);
        if (!res.ok) {
            throw new Error("No se pudo cargar la lista de chats");
        }
        const data = await res.json();
        setChats(Array.isArray(data) ? data : []);
        } catch (err) {
        console.error(err);
        setError("Error cargando chats");
        } finally {
        setLoadingChats(false);
        }
    };

    useEffect(() => {
        loadChats();
    }, [chatsVersion]);

    const formatDate = (iso) => {
        if (!iso) return "";
        try {
        const d = new Date(iso);
        return d.toLocaleString();
        } catch {
        return iso;
        }
    };

    const handleSelectChatClick = (chat) => {
        if (!chat?.id) return;
        // Guardar en localStorage por si Home lo usa
        localStorage.setItem("chatId", chat.id);
        onSelectChat && onSelectChat(chat.id);
    };

    return (
        <aside
            className="w-72 h-screen flex flex-col px-6 py-8 overflow-hidden"
            style={{
                background: "var(--bg-sidebar)",
                borderRight: "1px solid var(--border-soft)",
            }}
        >
        {/* HEADER */}
        <div className="mb-6">
            <h1
            className="text-lg font-semibold tracking-tight text-center"
            style={{ color: "var(--text-main)" }}
            >
            Asistente de documentos
            </h1>
        </div>

        {/* BOTÓN WORKSPACE */}
        <button
            onClick={onOpenWorkspace}
            className={`${btnBase} mb-6`}
            style={{
            background:
                activeView === "workspace"
                ? "var(--bg-soft-strong)"
                : "var(--bg-soft)",
            border: "1px solid var(--border-soft)",
            }}
            title="Gestiona varios PDFs en paralelo (workspaces)."
        >
            <Layers size={18} />
            Workspace de documentos
        </button>

        {/* BOTÓN NUEVO CHAT */}
        <button
        onClick={onNewChat}
        className={`${btnBase} mb-3 hover:bg-[var(--bg-soft)] border border-[var(--border-soft)]`}
        style={{
            background: "var(--bg-elevated)",
            color: "var(--text)",
        }}
        title="Crear un nuevo chat vacío."
        >
        <MessageSquarePlus size={18} />
        Nuevo chat
        </button>

        {/* HISTORIAL DE CHATS */}
        <div className="mt-4 flex-1 flex flex-col overflow-hidden">
            <div className="flex items-center justify-between mb-2">
                <span
                className="text-xs font-semibold uppercase tracking-wide"
                style={{ color: "var(--text-soft)" }}
                >
                Chats registrados
                </span>
                <button
                onClick={loadChats}
                className="p-1 rounded-lg text-[11px] border"
                style={{
                    borderColor: "var(--border-soft)",
                    color: "var(--text-soft)",
                }}
                title="Recargar lista de chats"
                >
                <RotateCcw size={12} />
                </button>
            </div>

            {/* SOLO ESTA PARTE TIENE SCROLL */}
            <div className="flex-1 overflow-y-auto pr-1 space-y-1">
                {loadingChats && (
                <p
                    className="text-xs"
                    style={{ color: "var(--text-soft)" }}
                >
                    Cargando chats...
                </p>
                )}

                {error && (
                <p className="text-xs text-red-500">
                    Ocurrió un error cargando los chats.
                </p>
                )}

                {!loadingChats && !error && chats.length === 0 && (
                <p
                    className="text-xs"
                    style={{ color: "var(--text-soft)" }}
                >
                    Todavía no hay chats guardados.
                </p>
                )}

                {!loadingChats &&
                !error &&
                chats.map((chat) => {
                    const isActive = chat.id === activeChatId;
                    return (
                    <button
                        key={chat.id}
                        onClick={() => handleSelectChatClick(chat)}
                        className="w-full flex items-start gap-2 px-2 py-2 rounded-lg hover:bg-[var(--bg-soft)] transition"
                    >
                        {/* ... resto de tu item de chat tal como ya lo tienes ... */}
                    </button>
                    );
                })}
            </div>
        </div>

        {/* BOTÓN CONFIGURACIÓN */}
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