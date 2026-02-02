//frontend-react/src/components/chat/SourcesCitation.jsx

/**
 * SourcesCitation Component
 * 
 * ✅ FIX Bug #5: Muestra fuentes ordenadas al final tipo Perplexity
 * 
 * Diseño limpio con iconos y separación visual clara
 */

import { FileText } from "lucide-react";

export default function SourcesCitation({ sources }) {
  if (!sources || sources.length === 0) {
    return null;
  }

  // Eliminar duplicados
  const uniqueSources = [...new Set(sources)];

  return (
    <div
      className="mt-4 pt-3 border-t"
      style={{
        borderColor: "var(--border-soft)",
      }}
    >
      <div className="flex items-center gap-2 mb-2">
        <FileText size={14} style={{ color: "var(--text-soft)" }} />
        <span
          className="text-xs font-semibold uppercase tracking-wide"
          style={{ color: "var(--text-soft)" }}
        >
          Fuentes consultadas
        </span>
      </div>

      <div className="space-y-1">
        {uniqueSources.map((source, idx) => (
          <div
            key={idx}
            className="flex items-start gap-2 text-xs px-2 py-1 rounded"
            style={{
              background: "var(--bg-elevated)",
              color: "var(--text-soft)",
            }}
          >
            <span
              className="flex-shrink-0 w-4 h-4 flex items-center justify-center rounded-full text-[10px] font-semibold"
              style={{
                background: "var(--border-soft)",
                color: "var(--text)",
              }}
            >
              {idx + 1}
            </span>
            <span className="flex-1" style={{ color: "var(--text)" }}>
              {source}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}
