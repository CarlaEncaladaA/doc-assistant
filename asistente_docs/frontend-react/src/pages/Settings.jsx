import { useState, useEffect } from "react";
import { Loader2 } from "lucide-react";
import GlobalFolderModal from "../components/settings/GlobalFolderModal";

const API_BASE = import.meta.env.VITE_API_URL || "http://localhost:8000";

export default function SettingsPage({ theme, onToggleTheme, onBack }) {
    const [globalFolderConfig, setGlobalFolderConfig] = useState({
        enabled: false,
        folder_path: null,
        total_documents: 0,
        total_chunks: 0,
        status: "not_configured",
    });
    const [showGlobalFolderModal, setShowGlobalFolderModal] = useState(false);
    const [indexingStatus, setIndexingStatus] = useState(null);

    // Cargar configuración al montar
    useEffect(() => {
        fetchGlobalFolderConfig();
    }, []);

    const fetchGlobalFolderConfig = async () => {
        try {
            const res = await fetch(`${API_BASE}/settings/global-folder`);
            const data = await res.json();
            setGlobalFolderConfig(data);
        } catch (err) {
            console.error("Error fetching global folder config:", err);
        }
    };

    const handleReindexGlobalFolder = async () => {
        setIndexingStatus("Reindexando carpeta global...");
        try {
            const res = await fetch(`${API_BASE}/settings/global-folder/reindex`, {
                method: "POST",
            });
            const data = await res.json();
            setIndexingStatus(null);
            await fetchGlobalFolderConfig();
            alert(`Reindexación completada: ${data.total_documents} documentos procesados (${data.added} nuevos, ${data.skipped} ya existentes)`);
        } catch (err) {
            setIndexingStatus(null);
            alert(`Error: ${err.message}`);
        }
    };

    const handleRemoveGlobalFolder = async () => {
        if (!confirm("¿Eliminar configuración de carpeta global? Los archivos PDF no se borrarán, solo la indexación.")) {
            return;
        }
        try {
            await fetch(`${API_BASE}/settings/global-folder`, { method: "DELETE" });
            await fetchGlobalFolderConfig();
            alert("Carpeta global eliminada exitosamente");
        } catch (err) {
            alert(`Error: ${err.message}`);
        }
    };

    const handleGlobalFolderConfigured = async () => {
        await fetchGlobalFolderConfig();
        setTimeout(() => {
            setShowGlobalFolderModal(false);
        }, 2000);
    };

    return (
        <div
            className="h-full w-full flex flex-col px-8 py-6 overflow-y-auto"
            style={{
            background: "var(--bg)",
            color: "var(--text)",
            }}
        >
            {/* HEADER */}
            <div className="flex items-center justify-between mb-6">
                <h1 className="text-2xl font-bold">Configuración</h1>

                <button
                    onClick={onBack}
                    className="px-4 py-2 rounded-lg text-sm hover:opacity-80 transition"
                    style={{
                        background: "var(--bg-soft)",
                        border: "1px solid var(--border-soft)",
                        boxShadow: "var(--shadow-soft)",
                    }}
                >
                    Volver al chat
                </button>
            </div>

            {/* TEMA */}
            <div
                className="p-5 rounded-2xl shadow-sm mb-4"
                style={{
                    background: "var(--bg-soft)",
                    border: "1px solid var(--border-soft)",
                }}
            >
                <h2 className="text-lg font-semibold mb-2">🌗 Tema</h2>

                <p
                    className="text-sm mb-3"
                    style={{ color: "var(--text-soft)" }}
                >
                    Cambia entre modo claro y oscuro.
                </p>

                <button
                    onClick={onToggleTheme}
                    className="px-4 py-2 rounded-lg text-sm font-medium hover:opacity-80 transition"
                    style={{
                        background: theme === "dark" ? "#fff" : "#000",
                        color: theme === "dark" ? "#000" : "#fff",
                        boxShadow: "var(--shadow-soft)",
                    }}
                >
                    {theme === "dark"
                        ? "Cambiar a modo Claro"
                        : "Cambiar a modo Oscuro"}
                </button>
            </div>

            {/* CARPETA GLOBAL */}
            <div
                className="p-5 rounded-2xl shadow-sm mb-4"
                style={{
                    background: "var(--bg-soft)",
                    border: "1px solid var(--border-soft)",
                }}
            >
                <h2 className="text-lg font-semibold mb-2">📁 Carpeta Global</h2>

                <p
                    className="text-sm mb-3"
                    style={{ color: "var(--text-soft)" }}
                >
                    Conecta una carpeta con PDFs que estará disponible para todos los chats
                    nuevos sin archivos cargados.
                </p>

                {/* Estado actual */}
                {globalFolderConfig.enabled ? (
                    <div
                        className="mb-3 p-3 rounded-lg"
                        style={{ background: "var(--bg-main)" }}
                    >
                        <p className="text-sm font-medium mb-1">
                            📂 {globalFolderConfig.folder_path}
                        </p>
                        <p className="text-xs" style={{ color: "var(--text-soft)" }}>
                            {globalFolderConfig.total_documents} documentos indexados
                            ({globalFolderConfig.total_chunks} fragmentos)
                        </p>
                    </div>
                ) : (
                    <p className="text-sm mb-3" style={{ color: "var(--text-soft)" }}>
                        No hay carpeta global configurada.
                    </p>
                )}

                {/* Controles */}
                <div className="flex gap-2 flex-wrap">
                    <button
                        onClick={() => setShowGlobalFolderModal(true)}
                        className="px-4 py-2 rounded-lg text-sm font-medium hover:opacity-80 transition"
                        style={{
                            background: "var(--accent)",
                            color: "#fff",
                            boxShadow: "var(--shadow-soft)",
                        }}
                    >
                        {globalFolderConfig.enabled ? "Cambiar Carpeta" : "Configurar"}
                    </button>

                    {globalFolderConfig.enabled && (
                        <>
                            <button
                                onClick={handleReindexGlobalFolder}
                                disabled={!!indexingStatus}
                                className="px-4 py-2 rounded-lg text-sm font-medium hover:opacity-80 transition disabled:opacity-60 disabled:cursor-not-allowed"
                                style={{
                                    background: "var(--bg-main)",
                                    border: "1px solid var(--border-soft)",
                                    boxShadow: "var(--shadow-soft)",
                                }}
                            >
                                Reindexar
                            </button>

                            <button
                                onClick={handleRemoveGlobalFolder}
                                disabled={!!indexingStatus}
                                className="px-4 py-2 rounded-lg text-sm font-medium hover:opacity-80 transition disabled:opacity-60 disabled:cursor-not-allowed"
                                style={{
                                    background: "var(--bg-main)",
                                    border: "1px solid var(--border-soft)",
                                    color: "#e74c3c",
                                    boxShadow: "var(--shadow-soft)",
                                }}
                            >
                                Eliminar
                            </button>
                        </>
                    )}
                </div>

                {/* Indicador de indexación */}
                {indexingStatus && (
                    <div
                        className="mt-3 p-3 rounded-lg flex items-center gap-2"
                        style={{
                            background: "var(--bg-main)",
                            border: "1px solid var(--border-soft)",
                        }}
                    >
                        <Loader2 className="animate-spin" size={16} />
                        <span className="text-sm">{indexingStatus}</span>
                    </div>
                )}
            </div>

            {/* ACERCA */}
            <div
                className="p-5 rounded-2xl shadow-sm"
                style={{
                    background: "var(--bg-soft)",
                    border: "1px solid var(--border-soft)",
                }}
            >
                <h2 className="text-lg font-semibold mb-2">Acerca del proyecto</h2>

                <p
                    className="text-sm leading-relaxed"
                    style={{ color: "var(--text-soft)" }}
                >
                    Este asistente permite cargar PDFs y realizar consultas usando
                    un modelo LLM remoto (Ollama) y una base vectorial FAISS.
                    Los chats sin archivos cargados pueden usar la carpeta global configurada arriba.
                </p>
            </div>

            {/* Modal de configuración */}
            <GlobalFolderModal
                isOpen={showGlobalFolderModal}
                onClose={() => setShowGlobalFolderModal(false)}
                onConfigured={handleGlobalFolderConfigured}
            />
        </div>
    );
}