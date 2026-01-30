// frontend-react/src/components/layout/Sidebar.jsx

/**
 * Sidebar Component - FIXED VERSION
 * 
 * ✅ Bug #1: Detecta chats nuevos inmediatamente con refreshToken
 */

import {
    MessageSquarePlus,
    RotateCcw,
    Settings,
    Trash2
} from "lucide-react";
import { useEffect, useState, useCallback } from "react";
import { useNavigate, useParams, useLocation } from "react-router-dom";

const API_BASE = import.meta.env.VITE_API_URL || "http://localhost:8000";

export default function Sidebar({
    onOpenSettings, refreshToken = 0
}) {
    const navigate = useNavigate();
    const { chatId } = useParams();
    const location = useLocation();
    
    // id real desde la URL (funciona igual para /:id y detecta /new)
    const activeChatIdFromUrl = location.pathname.split("/").filter(Boolean)[0];
    const activeChatId = activeChatIdFromUrl === "new" ? null : activeChatIdFromUrl;
    
    const [chats, setChats] = useState([]);
    const [loadingChats, setLoadingChats] = useState(false);
    const [error, setError] = useState(null);

    const btnBase =
        "w-full flex items-center gap-2 px-4 py-2 rounded-xl transition text-sm font-medium shadow-sm hover:opacity-90";

    // ───────────────────────────────────────────────
    // ✅ FIX Bug #1: Cargar lista de chats con cache-busting
    // ───────────────────────────────────────────────
    const loadChats = useCallback(async () => {
        try {
            setLoadingChats(true);
            setError(null);
            
            // ✅ FIX: Agregar timestamp para evitar cache
            const cacheBuster = Date.now();
            const res = await fetch(`${API_BASE}/chats?t=${cacheBuster}`, { 
                cache: "no-store",
                headers: {
                    'Cache-Control': 'no-cache, no-store, must-revalidate',
                    'Pragma': 'no-cache'
                }
            });
            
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
    }, []);

    // ✅ FIX Bug #1: Recargar cuando refreshToken cambia
    useEffect(() => {
        loadChats();
    }, [refreshToken, loadChats]);

    // ───────────────────────────────────────────────
    // Crear nuevo chat con nombre
    // ───────────────────────────────────────────────
    const handleNewChat = async () => {
        const chatName = window.prompt("Ingresa un nombre para el nuevo chat:", "Nuevo chat");
        if (!chatName || !chatName.trim()) return;

        try {
            const res = await fetch(`${API_BASE}/chats`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ title: chatName.trim() }),
            });
            if (!res.ok) throw new Error("Error creando chat");

            const data = await res.json();
            const newId = data.chat_id || data.id;

            // ✅ FIX Bug #1: Recargar inmediatamente después de crear
            await loadChats();

            // Navegar al nuevo chat
            navigate(`/${newId}`);
        } catch (err) {
            console.error("Error creando chat:", err);
            alert("Error al crear el chat. Inténtalo de nuevo.");
        }
    };

    const formatDate = (iso) => {
        if (!iso) return "";
        try {
            const d = new Date(iso);
            // Solo día y mes, ej: "27 nov"
            return d
                .toLocaleDateString("es-EC", {
                    day: "2-digit",
                    month: "short",
                })
                .replace(".", "");
        } catch {
            return "";
        }
    };

    const handleSelectChatClick = (chat) => {
        if (!chat?.id) return;
        navigate(`/${chat.id}`);
    };

    const handleRenameChat = async (chat) => {
        if (!chat?.id) return;

        const currentTitle = chat.title || "Chat sin título";
        const newTitle = window.prompt("Nuevo nombre para el chat:", currentTitle);
        if (!newTitle || !newTitle.trim() || newTitle.trim() === currentTitle) return;

        try {
            const res = await fetch(`${API_BASE}/chats/${chat.id}`, {
                method: "PATCH",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ title: newTitle.trim() }),
            });
            if (!res.ok) {
                console.error("Error renombrando chat", await res.text());
                return;
            }
            await loadChats();
        } catch (err) {
            console.error("Error renombrando chat", err);
        }
    };

    const handleDeleteChat = async (deletedChatId) => {
        if (!deletedChatId) return;
        const ok = window.confirm(
            "¿Seguro que deseas eliminar este chat? Esta acción no se puede deshacer."
        );
        if (!ok) return;

        try {
            const res = await fetch(`${API_BASE}/chats/${deletedChatId}`, {
                method: "DELETE",
            });
            if (!res.ok) {
                console.error("Error eliminando chat", await res.text());
                return;
            }

            // Si estamos viendo el chat eliminado, navegar a /new
            if (chatId === deletedChatId) {
                navigate("/new");
            }

            await loadChats();
        } catch (err) {
            console.error("Error eliminando chat", err);
        }
    };

    return (
        <aside
            className="flex flex-col h-screen px-6 py-8 overflow-hidden w-72"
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

            {/* BOTÓN NUEVO CHAT */}
            <button
                onClick={handleNewChat}
                className={`${btnBase} mb-3 hover:bg-[var(--bg-soft)] border border-[var(--border-soft)]`}
                style={{
                    background: "var(--bg-elevated)",
                    color: "var(--text)",
                }}
                title="Crear un nuevo chat."
            >
                <MessageSquarePlus size={18} />
                Nuevo chat
            </button>

            {/* HISTORIAL DE CHATS */}
            <div className="flex flex-col flex-1 mt-4 overflow-hidden">
                <div className="flex items-center justify-between mb-2">
                    <span
                        className="text-xs font-semibold tracking-wide uppercase"
                        style={{ color: "var(--text-soft)" }}
                    >
                        Chats registrados
                    </span>
                    <button
                        onClick={loadChats}
                        className="p-1 rounded-lg text-[11px] border"
                        style={{
                            borderColor: "var(--border-soft)",
                            background: "var(--bg-soft)",
                            color: "var(--text-soft)",
                        }}
                        title="Recargar lista de chats"
                    >
                        <RotateCcw size={14} />
                    </button>
                </div>

                {/* SOLO ESTA PARTE TIENE SCROLL */}
                <div className="flex-1 pr-1 space-y-1 overflow-y-auto">
                    {loadingChats && (
                        <p className="text-xs" style={{ color: "var(--text-soft)" }}>
                            Cargando chats...
                        </p>
                    )}

                    {error && (
                        <p className="text-xs text-red-500">
                            Ocurrió un error cargando los chats.
                        </p>
                    )}

                    {!loadingChats && !error && chats.length === 0 && (
                        <p className="text-xs" style={{ color: "var(--text-soft)" }}>
                            No hay chats registrados todavía.
                        </p>
                    )}

                    {!loadingChats &&
                        !error &&
                        chats.map((chat) => {
                            const isActive = activeChatId && String(chat?.id) === String(activeChatId);
                            const displayDateIso =
                                chat.last_used_at || chat.updated_at || chat.created_at;
                            const dateLabel = formatDate(displayDateIso);
                            const title = chat.title || "Chat sin título";

                            return (
                                <div
                                    key={chat.id}
                                    onClick={() => handleSelectChatClick(chat)}
                                    onDoubleClick={() => handleRenameChat(chat)}
                                    className={`w-full flex items-center gap-2 px-2 py-2 rounded-lg transition cursor-pointer
                                        hover:bg-[var(--bg-soft)]
                                        ${isActive ? "border border-[var(--border-soft)] font-semibold" : ""}
                                    `}
                                    style={{
                                        background: isActive ? "var(--bg-soft)" : "transparent",
                                        border: isActive ? "1px solid var(--border-soft)" : "1px solid transparent",
                                        boxShadow: isActive ? "0 0 0 1px var(--border-soft)" : "none",
                                    }}
                                >
                                    <div className="flex-1 min-w-0 text-left">
                                        <p
                                            className="text-sm font-medium truncate"
                                            style={{ color: "var(--text)" }}
                                        >
                                            {title}
                                        </p>
                                        <p
                                            className="text-[11px]"
                                            style={{ color: "var(--text-soft)" }}
                                        >
                                            {dateLabel}
                                        </p>
                                    </div>

                                    <span
                                        className="p-1 rounded hover:bg-[var(--bg-elevated)]"
                                        title="Eliminar chat"
                                        onClick={(e) => {
                                            e.stopPropagation();
                                            handleDeleteChat(chat.id);
                                        }}
                                    >
                                        <Trash2 size={14} />
                                    </span>
                                </div>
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
