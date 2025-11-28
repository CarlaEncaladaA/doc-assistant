// src/pages/Workspace.jsx
import { useEffect, useState, useRef } from "react";
import PDFWorkspaceTabs from "../components/documents/PDFWorkspaceTabs";
import WorkspaceQueryBox from "../components/documents/WorkspaceQueryBox";

const API_BASE = import.meta.env.VITE_API_URL;
const MAX_TABS = 15;

export default function Workspace() {
    const [documents, setDocuments] = useState([]);
    const [activeDocs, setActiveDocs] = useState([]);
    const [activeId, setActiveId] = useState(null);

    const [workspaces, setWorkspaces] = useState([]);
    const [currentWorkspace, setCurrentWorkspace] = useState(null);

    const [workspaceTitle, setWorkspaceTitle] = useState("");
    const [toasts, setToasts] = useState([]);

    const eventsRef = useRef(null);

    // ───────────────────────────────────────────────
    // TOASTS
    // ───────────────────────────────────────────────
    const pushToast = (msg) => {
        const id = Date.now();
        setToasts((t) => [...t, { id, msg }]);
        setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), 2500);
    };

        // ───────────────────────────────────────────────
    // Utilidades de fecha para Workspaces
    // ───────────────────────────────────────────────
    const formatWorkspaceDate = (isoString) => {
        if (!isoString) return "";
        const date = new Date(isoString);
        if (Number.isNaN(date.getTime())) return "";
        // Ejemplo: "27 nov"
        return date
            .toLocaleDateString("es-EC", { day: "2-digit", month: "short" })
            .replace(".", "");
    };

    const getWorkspaceLabel = (ws) => {
        const name = ws.name || ws.title || `Workspace ${ws.id}`;
        const rawDate = ws.updated_at || ws.created_at;
        const short = formatWorkspaceDate(rawDate);
        return short ? `${name} – ${short}` : name;
    };

    // ───────────────────────────────────────────────
    // Cargar documentos y workspaces
    // ───────────────────────────────────────────────
    const loadDocs = async () => {
        try {
            const res = await fetch(`${API_BASE}/documents`);
            const data = await res.json();
            setDocuments(data || []);
        } catch (e) {
            console.error(e);
        }
    };

    const loadWorkspaces = async () => {
        try {
            const res = await fetch(`${API_BASE}/workspaces`);
            const data = await res.json();
            setWorkspaces(data || []);
        } catch (e) {
            console.error(e);
        }
    };

    // ───────────────────────────────────────────────
    // Crear nuevo Workspace
    // ───────────────────────────────────────────────
    const createWorkspace = async () => {
        try {
            // 1) Pedir nombre al usuario antes de crear
            const suggested = `Workspace ${workspaces.length + 1}`;
            const rawName = window.prompt(
                "Nombre para el nuevo workspace:",
                suggested
            );

            const name = (rawName || "").trim();
            if (!name) {
                // usuario canceló o dejó vacío -> no hacemos nada
                return;
            }

            // 2) Crear workspace vacío en backend
            const res = await fetch(`${API_BASE}/workspaces`, { method: "POST" });
            if (!res.ok) {
                throw new Error("No se pudo crear el workspace");
            }
            const ws = await res.json();

            // 3) Guardar inmediatamente el nombre (y título legacy) en backend
            const patchBody = { name, title: name };
            await fetch(`${API_BASE}/workspaces/${ws.id}`, {
                method: "PATCH",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(patchBody),
            });

            const mergedWs = { ...ws, ...patchBody };

            // 4) Actualizar estado local
            setCurrentWorkspace(mergedWs);
            setWorkspaceTitle(name);
            setActiveDocs([]);
            setActiveId(null);

            pushToast("🆕 Workspace creado");
            loadWorkspaces();
        } catch (e) {
            console.error(e);
            pushToast("⚠️ Error al crear workspace");
        }
    };

    // ───────────────────────────────────────────────
    // Guardar Workspace
    // ───────────────────────────────────────────────
    const saveWorkspace = async () => {
        if (!currentWorkspace?.id) return;

        const effectiveTitle =
            workspaceTitle ||
            currentWorkspace?.name ||
            currentWorkspace?.title ||
            null;

        const patch = {
            name: effectiveTitle,
            title: effectiveTitle,
            tabs: activeDocs.map((d) => ({
                doc_id: d.id,
                filename: d.filename,
            })),
            active_tab: activeId,
        };

        await fetch(`${API_BASE}/workspaces/${currentWorkspace.id}`, {
            method: "PATCH",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(patch),
        });

        loadWorkspaces();
    };

    // ───────────────────────────────────────────────
    // Abrir Workspace
    // ───────────────────────────────────────────────
    const openWorkspace = async (ws) => {
        try {
            const res = await fetch(`${API_BASE}/workspaces/${ws.id}`);
            const full = await res.json();

            const tabs = (full.tabs || [])
                .map((t) => documents.find((d) => d.id === t.doc_id))
                .filter(Boolean)
                .slice(0, MAX_TABS);

            setCurrentWorkspace(full);
            setWorkspaceTitle(
                full.name || full.title || ""
            );
            setActiveDocs(tabs);
            setActiveId(full.active_tab || tabs[0]?.id || null);

            pushToast("📂 Workspace abierto");
        } catch (e) {
            console.error(e);
        }
    };

    // ───────────────────────────────────────────────
    // Eventos SSE
    // ───────────────────────────────────────────────
    const initEvents = () => {
        if (eventsRef.current) return;

        const ev = new EventSource(`${API_BASE}/events/workspace`);
        eventsRef.current = ev;

        ev.onmessage = (e) => {
            try {
                const data = JSON.parse(e.data || "{}");
                if (!data.event) return;

                if (data.event === "documents_updated") loadDocs();
                if (data.event === "workspace_updated") loadWorkspaces();
            } catch (err) {
                console.error(err);
            }
        };
    };

    // ───────────────────────────────────────────────
    // Manejo de Tabs
    // ───────────────────────────────────────────────
    const openDocTab = (doc) => {
        if (activeDocs.find((d) => d.id === doc.id)) {
            setActiveId(doc.id);
            return;
        }

        if (activeDocs.length >= MAX_TABS) {
            pushToast(`⚠️ Máximo ${MAX_TABS} PDFs en Workspace`);
            return;
        }

        const updated = [...activeDocs, doc];
        setActiveDocs(updated);
        setActiveId(doc.id);

        pushToast(`📌 Abierto: ${doc.filename}`);
        setTimeout(saveWorkspace, 50);
    };

    const closeDocTab = (docId) => {
        const updated = activeDocs.filter((d) => d.id !== docId);
        setActiveDocs(updated);

        if (docId === activeId) {
            setActiveId(updated[0]?.id || null);
        }
        setTimeout(saveWorkspace, 50);
    };

    // ───────────────────────────────────────────────
    // INIT
    // ───────────────────────────────────────────────
    useEffect(() => {
        loadDocs();
        loadWorkspaces();
        initEvents();
        return () => {
            if (eventsRef.current) {
                eventsRef.current.close();
                eventsRef.current = null;
            }
        };
    }, []);

    // ───────────────────────────────────────────────
    // RENDER UI
    // ───────────────────────────────────────────────
    return (
        <div className="w-full h-full flex bg-[var(--bg-main)] overflow-hidden">
            {/* LEFT (panel de workspaces + PDFs) */}
            <div className="flex-1 flex flex-col p-4 gap-3 overflow-hidden">

                {/* HEADER */}
                <div className="flex items-center gap-2">

                    {/* New Workspace */}
                    <button
                        onClick={createWorkspace}
                        className="px-3 py-2 rounded-xl text-sm font-medium shadow-sm"
                        style={{
                            background: "var(--bg-soft)",
                            border: "1px solid var(--border-soft)",
                            color: "var(--text)",
                        }}
                    >
                        + Nuevo Workspace
                    </button>

                    {/* SELECT WORKSPACE */}
                    <select
                        className="px-3 py-2 rounded-xl text-sm outline-none"
                        style={{
                            background: "var(--bg-soft)",
                            border: "1px solid var(--border-soft)",
                            color: "var(--text)",
                        }}
                        value={currentWorkspace?.id || ""}
                        onChange={(e) => {
                            const ws = workspaces.find((w) => w.id === e.target.value);
                            if (ws) openWorkspace(ws);
                        }}
                    >
                        <option value="">
                            {currentWorkspace?.name ||
                                currentWorkspace?.title ||
                                "Abrir workspace..."}
                        </option>

                        {workspaces.map((ws) => (
                            <option key={ws.id} value={ws.id}>
                                {getWorkspaceLabel(ws)}
                            </option>
                        ))}

                    </select>

                    {/* SAVE */}
                    {currentWorkspace?.id && (
                        <button
                            onClick={() => {
                                saveWorkspace();
                                pushToast("💾 Workspace guardado");
                            }}
                            className="px-3 py-2 rounded-xl text-sm font-medium"
                            style={{
                                background: "var(--bg-soft)",
                                border: "1px solid var(--border-soft)",
                                color: "var(--text)",
                            }}
                        >
                            Guardar
                        </button>
                    )}
                </div>

                {/* BLOQUE INFERIOR: ocupa el espacio restante */}
                <div className="flex-1 flex flex-col gap-3 min-h-0">

                    {/* TITLE + DATE */}
                    {currentWorkspace && (
                        <div
                            className="px-3 py-2 rounded-xl shadow-sm flex flex-col gap-1"
                            style={{
                                background: "var(--bg-soft)",
                                border: "1px solid var(--border-soft)",
                                color: "var(--text)",
                            }}
                        >
                            <input
                                type="text"
                                value={workspaceTitle}
                                onChange={(e) => setWorkspaceTitle(e.target.value)}
                                placeholder="Título del workspace..."
                                className="w-full bg-transparent outline-none text-base"
                            />

                            <div
                                className="text-xs"
                                style={{ color: "var(--text-soft)" }}
                            >
                                Creado:{" "}
                                {new Date(currentWorkspace.created_at).toLocaleString(
                                    "es-EC",
                                    {
                                        hour12: false,
                                        year: "numeric",
                                        month: "short",
                                        day: "numeric",
                                        hour: "2-digit",
                                        minute: "2-digit",
                                    }
                                )}
                            </div>
                        </div>
                    )}

                    {/* LISTA DE DOCUMENTOS */}
                    <div className="rounded-2xl p-3 flex gap-2 flex-wrap card-soft">
                        {documents.length === 0 && (
                            <div className="text-sm" style={{ color: "var(--text-soft)" }}>
                                No hay documentos aún.
                            </div>
                        )}

                        {documents.map((doc) => (
                            <button
                                key={doc.id}
                                onClick={() => openDocTab(doc)}
                                className="px-2 py-1 rounded-lg text-sm"
                                style={{
                                    background: "var(--bg-main)",
                                    border: "1px solid var(--border-soft)",
                                    color: "var(--text)",
                                }}
                            >
                                {doc.filename}
                            </button>
                        ))}
                    </div>

                    {/* TABS + PDF VIEWER */}
                    <div className="flex-1 min-h-0 card-soft overflow-hidden">
                        <div className="w-full h-full overflow-y-auto">
                            <PDFWorkspaceTabs
                                activeDocs={activeDocs}
                                activeId={activeId}
                                onSelectDoc={(id) => {
                                    setActiveId(id);
                                    setTimeout(saveWorkspace, 50);
                                }}
                                onCloseDoc={closeDocTab}
                            />
                        </div>
                    </div>
                </div>
            </div>

            {/* RIGHT PANEL — QUERYBOX */}
            <div className="w-[420px] h-full border-l border-[var(--border-soft)] flex flex-col overflow-hidden">
                <div className="flex-1 overflow-y-auto">
                    <WorkspaceQueryBox activeDocId={activeId} />
                </div>
            </div>

            {/* TOASTS */}
            <div className="fixed bottom-4 right-4 flex flex-col gap-2 z-50">
                {toasts.map((t) => (
                    <div
                        key={t.id}
                        className="px-3 py-2 rounded-lg text-sm shadow"
                        style={{
                            background: "var(--toast-bg)",
                            color: "var(--toast-text)",
                        }}
                    >
                        {t.msg}
                    </div>
                ))}
            </div>
        </div>
    );
}