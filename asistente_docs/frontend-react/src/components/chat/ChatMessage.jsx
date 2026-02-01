//frontend-react/src/components/chat/ChatMessage.jsx

/**
 * ChatMessage Component - FIXED VERSION
 * 
 * ✅ Bug C: Muestra texto bien formateado con párrafos y listas
 * ✅ Bug #5: Separa respuesta de fuentes, muestra fuentes al final tipo Perplexity
 */

import SourcesCitation from "./SourcesCitation";

// ✅ FIX Bug C: Helper para renderizar texto con formato
function FormattedText({ text }) {
    if (!text) return null;
    
    // Dividir por párrafos (doble salto de línea)
    const paragraphs = text.split(/\n\n+/).filter(p => p.trim());
    
    return (
        <>
            {paragraphs.map((paragraph, idx) => {
                // Verificar si es una lista (empieza con - o número)
                const lines = paragraph.split('\n');
                const isListBlock = lines.every(line => 
                    /^[-•*]\s/.test(line.trim()) || 
                    /^\d+[.)]\s/.test(line.trim()) ||
                    line.trim() === ''
                );
                
                if (isListBlock && lines.length > 1) {
                    // Renderizar como lista
                    const items = lines.filter(line => line.trim());
                    return (
                        <ul key={idx} className="list-disc list-inside mb-3 space-y-1">
                            {items.map((item, itemIdx) => (
                                <li key={itemIdx} className="text-inherit">
                                    {item.replace(/^[-•*]\s*/, '').replace(/^\d+[.)]\s*/, '')}
                                </li>
                            ))}
                        </ul>
                    );
                }
                
                // Renderizar como párrafo normal
                return (
                    <p key={idx} className="mb-3 last:mb-0">
                        {paragraph.split('\n').map((line, lineIdx) => (
                            <span key={lineIdx}>
                                {line}
                                {lineIdx < paragraph.split('\n').length - 1 && <br />}
                            </span>
                        ))}
                    </p>
                );
            })}
        </>
    );
}

export default function ChatMessage({ type, text, sources }) {
    const isUser = type === "user";
    const isDocument = type === "document";
    const isError = type === "error";
    const isAI = type === "ai";

    // ============================
    // 📌 MENSAJE DEL USUARIO
    // ============================
    if (isUser) {
        return (
            <div className="flex justify-end mb-3 px-4">
                <div
                    className="px-4 py-2 rounded-2xl max-w-[55%]"
                    style={{
                        background: "var(--bubble-user)",
                        color: "var(--bubble-user-text)",
                        boxShadow: "var(--shadow-soft)",
                    }}
                >
                    {text}
                </div>
            </div>
        );
    }

    // ============================
    // 📄 DOCUMENTO CARGADO
    // ============================
    if (isDocument) {
        return (
            <div className="flex justify-start mb-3 px-4">
                <div
                    className="px-4 py-2 rounded-2xl max-w-[60%] backdrop-blur-md"
                    style={{
                        background: "var(--bubble-doc)",
                        color: "var(--bubble-doc-text)",
                        border: "1px solid var(--border-soft)",
                        boxShadow: "var(--shadow-soft)",
                    }}
                >
                    📄 {text}
                </div>
            </div>
        );
    }

    // ============================
    // ❌ ERROR
    // ============================
    if (isError) {
        return (
            <div className="flex justify-start mb-4 px-4">
                <div
                    className="px-4 py-2 rounded-xl max-w-[70%]"
                    style={{
                        background: "var(--bubble-error)",
                        color: "var(--bubble-error-text)",
                        border: "1px solid var(--border-soft)",
                        boxShadow: "var(--shadow-soft)",
                    }}
                >
                    {text}
                </div>
            </div>
        );
    }

    // ============================
    // 🤖 RESPUESTA DEL MODELO
    // ============================
    if (isAI) {
        const welcomeText =
            "¡Hola! Pregunta sobre tus PDFs o conecta una carpeta para analizarlos.";

        const isWelcome = text === welcomeText;

        // ✅ FIX Bug C: Ya NO hay citas inline, el texto viene limpio
        // Las fuentes vienen por separado en el prop 'sources'
        let mainText = text;
        let extractedSources = sources || [];

        // Fallback: detectar si aún hay fuentes embebidas (por compatibilidad)
        const sourcesMarker = "\n\n---\n**Fuentes:**\n";
        if (text && text.includes(sourcesMarker)) {
            const parts = text.split(sourcesMarker);
            mainText = parts[0].trim();
            
            if (!extractedSources.length && parts[1]) {
                extractedSources = parts[1]
                    .split("\n")
                    .filter(line => line.trim() && /^\d+\./.test(line.trim()))
                    .map(line => line.replace(/^\d+\.\s*/, "").trim());
            }
        }

        return (
            <div className={`flex mb-6 px-4 ${isWelcome ? "justify-center" : "justify-start"}`}>
                <div className={`max-w-[75%] ${isWelcome ? "text-center" : ""}`}>
                    <div
                        className="leading-relaxed"
                        style={{
                            color: "var(--ai-text)",
                            lineHeight: "1.6",
                            fontSize: "0.97rem",
                        }}
                    >
                        {/* ✅ FIX Bug C: Usar componente de formato */}
                        <FormattedText text={mainText} />
                    </div>
                    
                    {/* ✅ FIX Bug #5: Mostrar fuentes al final con componente dedicado */}
                    {!isWelcome && extractedSources.length > 0 && (
                        <SourcesCitation sources={extractedSources} />
                    )}
                </div>
            </div>
        );
    }

    return null;
}
