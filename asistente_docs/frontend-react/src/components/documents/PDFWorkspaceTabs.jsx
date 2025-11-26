// src/components/documents/PDFWorkspaceTabs.jsx
import { useState, useMemo } from "react";
import { Document, Page, pdfjs } from "react-pdf";

import "react-pdf/dist/Page/TextLayer.css";
import "react-pdf/dist/Page/AnnotationLayer.css";

const API_BASE = import.meta.env.VITE_API_URL;

// Configuración PDF.js
pdfjs.GlobalWorkerOptions.workerSrc = new URL(
    "pdfjs-dist/build/pdf.worker.min.mjs",
    import.meta.url
).toString();

export default function PDFWorkspaceTabs({
    activeDocs = [],
    activeId,
    onSelectDoc,
    onCloseDoc,
}) {
    const activeDoc = activeDocs.find((d) => d.id === activeId) || null;

    const [numPages, setNumPages] = useState(null);
    const [pageNumber, setPageNumber] = useState(1);
    const [error, setError] = useState(null);
    const [closingId, setClosingId] = useState(null);

    const fileUrl = useMemo(() => {
        if (!activeDoc) return null;
        return `${API_BASE}/files/${activeDoc.id}`;
    }, [activeDoc]);

    const onDocumentLoadSuccess = ({ numPages }) => {
        setNumPages(numPages);
        setPageNumber(1);
        setError(null);
    };

    const onDocumentLoadError = (err) => {
        console.error("Error cargando PDF:", err);
        setError("No se pudo cargar el PDF. Verifica el servidor.");
    };

    const handleClose = (docId) => {
        setClosingId(docId);
        setTimeout(() => {
            onCloseDoc(docId);
            setClosingId(null);
        }, 180); // duración animación cierre
    };

    const canGoPrev = pageNumber > 1;
    const canGoNext = numPages && pageNumber < numPages;

    return (
        <div className="w-full h-full flex flex-col">

            {/* TABS */}
            <div
                className="flex items-center gap-2 px-3 py-2 border-b overflow-x-auto"
                style={{ borderColor: "var(--border-soft)" }}
            >
                {activeDocs.length === 0 && (
                    <div className="text-sm" style={{ color: "var(--text-soft)" }}>
                        No hay PDFs abiertos.
                    </div>
                )}

                {activeDocs.map((doc) => {
                    const isActive = doc.id === activeId;

                    return (
                        <div
                            key={doc.id}
                            className={`
                                flex items-center gap-2 px-3 py-1 rounded-xl text-sm cursor-pointer whitespace-nowrap
                                transition-all duration-200 ease-out

                                ${isActive ? "tab-active" : "tab-idle"}
                                ${closingId === doc.id ? "tab-closing" : "tab-opening"}
                            `}
                            onClick={() => onSelectDoc(doc.id)}
                            style={{
                                background: isActive ? "var(--bg-main)" : "transparent",
                                border: isActive
                                    ? "1px solid var(--border-soft)"
                                    : "1px solid transparent",
                                color: "var(--text)",
                            }}
                        >
                            <span>{doc.filename}</span>

                            <button
                                onClick={(e) => {
                                    e.stopPropagation();
                                    handleClose(doc.id);
                                }}
                                className="text-xs px-2 py-0.5 rounded-md transition opacity-70 hover:opacity-100"
                                style={{
                                    background: "var(--bg-soft)",
                                    border: "1px solid var(--border-soft)",
                                    color: "var(--text-soft)",
                                }}
                            >
                                ✕
                            </button>
                        </div>
                    );
                })}
            </div>

            {/* VISOR PDF */}
            <div className="flex-1 min-h-0">
                {!activeDoc ? (
                    <div className="h-full flex items-center justify-center">
                        <div className="text-sm" style={{ color: "var(--text-soft)" }}>
                            Selecciona un PDF para visualizarlo
                        </div>
                    </div>
                ) : (
                    <div className="w-full h-full flex flex-col">
                        <div className="flex-1 min-h-0 flex items-center justify-center overflow-auto bg-[var(--bg-main)]">
                            {error ? (
                                <div
                                    className="text-sm text-center px-4"
                                    style={{ color: "var(--text-soft)" }}
                                >
                                    {error}
                                </div>
                            ) : (
                                <Document
                                    file={fileUrl}
                                    onLoadSuccess={onDocumentLoadSuccess}
                                    onLoadError={onDocumentLoadError}
                                    loading={
                                        <div className="text-sm" style={{ color: "var(--text-soft)" }}>
                                            Cargando PDF…
                                        </div>
                                    }
                                >
                                    <Page pageNumber={pageNumber} width={800} />
                                </Document>
                            )}
                        </div>

                        {/* CONTROLES */}
                        <div
                            className="flex items-center justify-center gap-4 py-2 text-xs"
                            style={{
                                borderTop: "1px solid var(--border-soft)",
                                background: "var(--bg-soft)",
                                color: "var(--text-soft)",
                            }}
                        >
                            <button
                                onClick={() => canGoPrev && setPageNumber((p) => p - 1)}
                                disabled={!canGoPrev}
                                className="px-2 py-1 rounded-lg text-xs disabled:opacity-50 disabled:cursor-not-allowed"
                                style={{
                                    background: "var(--bg-main)",
                                    border: "1px solid var(--border-soft)",
                                }}
                            >
                                Anterior
                            </button>

                            <span>
                                Página {pageNumber}
                                {numPages ? ` de ${numPages}` : ""}
                            </span>

                            <button
                                onClick={() => canGoNext && setPageNumber((p) => p + 1)}
                                disabled={!canGoNext}
                                className="px-2 py-1 rounded-lg text-xs disabled:opacity-50 disabled:cursor-not-allowed"
                                style={{
                                    background: "var(--bg-main)",
                                    border: "1px solid var(--border-soft)",
                                }}
                            >
                                Siguiente
                            </button>
                        </div>
                    </div>
                )}
            </div>
        </div>
    );
}