import ModalPDF from "./ModalPDF";

export default function PDFWorkspaceTabs({
    activeDocs = [],
    activeId,
    onSelectDoc,
    onCloseDoc,
    }) {
    const activeDoc = activeDocs.find((d) => d.id === activeId);

    return (
        <div className="w-full h-full flex flex-col">
        {/* Tabs bar */}
        <div
            className="flex items-center gap-2 px-3 py-2 border-b overflow-x-auto"
            style={{ borderColor: "var(--border-soft)" }}
        >
            {activeDocs.length === 0 && (
            <div className="text-sm" style={{ color: "var(--text-soft)" }}>
                No hay PDFs abiertos.
            </div>
            )}

            {activeDocs.map((doc) => (
            <div
                key={doc.id}
                className="flex items-center gap-2 px-3 py-1 rounded-xl text-sm cursor-pointer whitespace-nowrap"
                onClick={() => onSelectDoc(doc.id)}
                style={{
                background:
                    doc.id === activeId ? "var(--bg-main)" : "transparent",
                border:
                    doc.id === activeId
                    ? "1px solid var(--border-soft)"
                    : "1px solid transparent",
                }}
            >
                <span>{doc.filename}</span>
                <button
                onClick={(e) => {
                    e.stopPropagation();
                    onCloseDoc(doc.id);
                }}
                className="text-xs px-2 py-0.5 rounded-md"
                style={{
                    background: "var(--bg-soft)",
                    border: "1px solid var(--border-soft)",
                }}
                >
                ✕
                </button>
            </div>
            ))}
        </div>

        {/* Viewer */}
        <div className="flex-1 min-h-0">
            {!activeDoc ? (
            <div className="h-full flex items-center justify-center">
                <div
                className="text-sm"
                style={{ color: "var(--text-soft)" }}
                >
                Selecciona un PDF para visualizarlo
                </div>
            </div>
            ) : (
            <ModalPDF doc={activeDoc} />
            )}
        </div>
        </div>
    );
}