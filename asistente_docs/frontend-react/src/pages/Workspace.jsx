// src/pages/Workspace.jsx
import { useEffect, useState, useRef } from "react";
import PDFWorkspaceTabs from "../components/documents/PDFWorkspaceTabs";
import WorkspaceQueryBox from "../components/documents/WorkspaceQueryBox";
import ModalPDF from "../components/documents/ModalPDF";

const API_BASE = import.meta.env.VITE_API_URL || "http://localhost:8000";
const MAX_TABS = 15;
const MAX_UPLOAD_WORKSPACE = 10; // límite de PDFs por subida

export default function Workspace() {
    const [documents, setDocuments] = useState([]);
    const [activeDocs, setActiveDocs] = useState([]);
    const [activeId, setActiveId] = useState(null);

    const [workspaces, setWorkspaces] = useState([]);
    const [currentWorkspace, setCurrentWorkspace] = useState(null);

    const [workspaceTitle, setWorkspaceTitle] = useState("");
    const [toasts, setToasts] = useState([]);

    const [showUploadModal, setShowUploadModal] = useState(false);
    const [isUploading, setIsUploading] = useState(false);
    const [uploadError, setUploadError] = useState("");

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
            const res = await fetch(`${API_BASE}/workspaces`, { method: "POST" });
            const ws = await res.json();

            const autoName = `Workspace ${workspaces.length + 1}`;

            setCurrentWorkspace(ws);
            setWorkspaceTitle(autoName);

            await fetch(`${API_BASE}/workspaces/${ws.id}`, {
                method: "PATCH",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ title: autoName }),
            });

            setActiveDocs([]);
            setActiveId(null);

            pushToast("🆕 Workspace creado");
            loadWorkspaces();
        } catch (e) {
            console.error(e);
        }
    };

    // ───────────────────────────────────────────────
    // Guardar Workspace
    // ───────────────────────────────────────────────
    const saveWorkspace = async () => {
        if (!currentWorkspace?.id) return;

        const patch = {
            title: workspaceTitle,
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
            setWorkspaceTitle(full.title || "");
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
    // Agregar PDFs al Workspace (abre modal)
    // ───────────────────────────────────────────────
    const handleAddPdfsClick = () => {
        if (!currentWorkspace?.id) {
            pushToast("Primero crea o abre un workspace");
            return;
        }
        setUploadError("");
        setShowUploadModal(true);
    };

    const handleFilesSelected = async (e) => {
        const allFiles = Array.from(e.target.files || []);
        if (!allFiles.length) return;

        const pdfs = allFiles.filter((f) =>
            f.name.toLowerCase().endsWith(".pdf")
        );

        if (!pdfs.length) {
            setUploadError("Solo se aceptan archivos PDF.");
            e.target.value = "";
            return;
        }

        const limited = pdfs.slice(0, MAX_UPLOAD_WORKSPACE);

        setIsUploading(true);
        setUploadError("");

        const uploadedDocs = [];

        try {
            for (const file of limited) {
                const formData = new FormData();
                formData.append("file", file);

                const res = await fetch(`${API_BASE}/upload`, {
                    method: "POST",
                    body: formData,
                });

                if (!res.ok) {
                    console.error("Error al subir PDF", await res.text());
                    pushToast(`Error al subir ${file.name}`);
                    continue;
                }

                const data = await res.json();
                uploadedDocs.push({
                    id: data.document_id,
                    filename: data.filename,
                });
            }

            if (uploadedDocs.length) {
                await loadDocs();
                uploadedDocs.forEach((doc) => openDocTab(doc));
            }

            setShowUploadModal(false);
        } catch (err) {
            console.error(err);
            setUploadError("Ocurrió un error al subir los archivos.");
        } finally {
            setIsUploading(false);
            e.target.value = "";
        }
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
            {/* LEFT */}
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
                            {currentWorkspace?.title || "Abrir workspace..."}
                        </option>

                        {workspaces.map((ws) => (
                            <option key={ws.id} value={ws.id}>
                                {ws.title || `Workspace ${ws.id}`}
                            </option>
                        ))}
                    </select>

                    {/* AGREGAR PDFs AL WORKSPACE */}
                    <button
                        onClick={handleAddPdfsClick}
                        disabled={!currentWorkspace?.id}
                        className="px-3 py-2 rounded-xl text-sm font-medium shadow-sm disabled:opacity-50 disabled:cursor-not-allowed"
                        style={{
                            background: "var(--bg-soft)",
                            border: "1px solid var(--border-soft)",
                            color: "var(--text)",
                        }}
                    >
                        Agregar PDFs al workspace
                    </button>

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

                {/* TABS + PDF VIEWER */}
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

            {/* MODAL PDFs WORKSPACE */}
            <ModalPDF open={showUploadModal} onClose={() => setShowUploadModal(false)}>
                <h2 className="text-base font-semibold mb-2">
                    Agregar PDFs al Workspace
                </h2>
                <p className="text-xs mb-3" style={{ color: "var(--text-soft)" }}>
                    Selecciona hasta {MAX_UPLOAD_WORKSPACE} archivos PDF para este workspace.
                </p>

                <label
                    className="w-full border border-dashed rounded-xl p-6 text-center cursor-pointer text-sm mb-2"
                    style={{
                        borderColor: "var(--border-soft)",
                        background: "var(--bg-main)",
                        color: "var(--text)",
                    }}
                >
                    {isUploading ? "Subiendo archivos..." : "Haz clic aquí o arrastra tus PDFs"}
                    <input
                        type="file"
                        accept="application/pdf"
                        multiple
                        className="hidden"
                        onChange={handleFilesSelected}
                        disabled={isUploading}
                    />
                </label>

                {uploadError && (
                    <div className="text-xs mb-2" style={{ color: "var(--danger)" }}>
                        {uploadError}
                    </div>
                )}

                <div className="flex justify-end gap-2 mt-2">
                    <button
                        onClick={() => setShowUploadModal(false)}
                        className="px-3 py-1 rounded-lg text-sm"
                        disabled={isUploading}
                        style={{
                            background: "var(--bg-main)",
                            border: "1px solid var(--border-soft)",
                            color: "var(--text)",
                        }}
                    >
                        Cancelar
                    </button>
                </div>
            </ModalPDF>
        </div>
    );
}