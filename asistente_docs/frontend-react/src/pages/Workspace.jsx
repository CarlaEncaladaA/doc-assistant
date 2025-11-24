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

    const [toasts, setToasts] = useState([]);
    const eventsRef = useRef(null);

    const pushToast = (msg) => {
        const id = Date.now();
        setToasts((t) => [...t, { id, msg }]);
        setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), 2500);
    };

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

    const createWorkspace = async () => {
        const res = await fetch(`${API_BASE}/workspaces`, { method: "POST" });
        const ws = await res.json();
        setCurrentWorkspace(ws);
        setActiveDocs([]);
        setActiveId(null);
        pushToast("🆕 Workspace creado");
        loadWorkspaces();
    };

    const saveWorkspace = async () => {
        if (!currentWorkspace?.id) return;

        const patch = {
        tabs: activeDocs.map((d) => ({ doc_id: d.id, filename: d.filename })),
        active_tab: activeId,
        };

        await fetch(`${API_BASE}/workspaces/${currentWorkspace.id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(patch),
        });

        loadWorkspaces();
    };

    const openWorkspace = async (ws) => {
        const res = await fetch(`${API_BASE}/workspaces/${ws.id}`);
        const full = await res.json();

        const tabs = (full.tabs || [])
        .map((t) => documents.find((d) => d.id === t.doc_id))
        .filter(Boolean)
        .slice(0, MAX_TABS);

        setCurrentWorkspace(full);
        setActiveDocs(tabs);
        setActiveId(full.active_tab || tabs[0]?.id || null);
        pushToast(`📂 Workspace abierto`);
    };

    const initEvents = () => {
        if (eventsRef.current) return;

        const ev = new EventSource(`${API_BASE}/events/workspace`);
        eventsRef.current = ev;

        ev.onmessage = (msg) => {
        try {
            const data = JSON.parse(msg.data);
            if (data.event === "pdf_added") {
            pushToast(`📄 Nuevo PDF: ${data.filename}`);
            loadDocs();
            }
            if (data.event === "pdf_deleted") {
            pushToast("🗑️ PDF eliminado");
            loadDocs();
            setActiveDocs((prev) => prev.filter((d) => d.id !== data.doc_id));
            if (activeId === data.doc_id) setActiveId(null);
            }
            if (data.event === "workspace_updated") {
            loadWorkspaces();
            }
        } catch (e) {
            console.error(e);
        }
        };
    };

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

        if (activeId === docId) {
        setActiveId(updated[0]?.id ?? null);
        }

        setTimeout(saveWorkspace, 50);
    };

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
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, []);

    return (
        <div className="w-full h-full flex bg-[var(--bg-main)]">
        {/* LEFT */}
        <div className="flex-1 flex flex-col p-4 gap-3">
            {/* Header */}
            <div className="flex items-center gap-2">
            <button
                onClick={createWorkspace}
                className="px-3 py-2 rounded-xl text-sm font-medium"
                style={{ background: "var(--accent)", color: "#fff" }}
            >
                + Nuevo Workspace
            </button>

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
                <option value="">Abrir workspace...</option>
                {workspaces.map((ws) => (
                <option key={ws.id} value={ws.id}>
                    {ws.title || ws.id}
                </option>
                ))}
            </select>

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
                }}
                >
                Guardar
                </button>
            )}
            </div>

            {/* Docs list */}
            <div
            className="rounded-2xl p-3 flex gap-2 flex-wrap"
            style={{
                background: "var(--bg-soft)",
                border: "1px solid var(--border-soft)",
            }}
            >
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
                }}
                >
                {doc.filename}
                </button>
            ))}
            </div>

            {/* Tabs + Viewer */}
            <div className="flex-1 min-h-0 card-soft">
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

        {/* RIGHT - QueryBox propio */}
        <div className="w-[420px] h-full">
            <WorkspaceQueryBox activeDocId={activeId} />
        </div>

        {/* Toasts */}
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