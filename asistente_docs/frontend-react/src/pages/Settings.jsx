export default function SettingsPage({ theme, onToggleTheme, onBack }) {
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
                    Próximamente podrás conectar este chat a carpetas externas con
                    cientos de PDFs sin cargarlos uno por uno.
                </p>
            </div>
        </div>
    );
}