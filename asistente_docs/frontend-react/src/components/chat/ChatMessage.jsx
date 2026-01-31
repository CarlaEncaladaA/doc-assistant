//frontend-react/src/components/chat/ChatMessage.jsx

/**
 * ChatMessage Component - FIXED VERSION
 * 
 * ✅ Bug #5: Separa respuesta de fuentes, muestra fuentes al final tipo Perplexity
 * ✅ Renderiza markdown básico (negritas, listas)
 */

import SourcesCitation from "./SourcesCitation";

/**
 * Renderiza texto con markdown básico (negritas y listas)
 */
function FormattedText({ text }) {
    if (!text) return null;
    
    // Dividir por párrafos (doble salto de línea)
    const paragraphs = text.split(/\n\n+/);
    
    return (
        <>
            {paragraphs.map((para, pIdx) => {
                const trimmed = para.trim();
                if (!trimmed) return null;
                
                // Detectar si es una lista (líneas que empiezan con -, •, o números)
                const lines = trimmed.split('\n');
                const isListBlock = lines.every(line => 
                    /^(\s*[-•*]\s+|\s*\d+\.\s+)/.test(line) || !line.trim()
                );
                
                if (isListBlock) {
                    return (
                        <ul key={pIdx} className="list-disc list-inside my-2 space-y-1">
                            {lines.map((line, lIdx) => {
                                const content = line.replace(/^(\s*[-•*]\s+|\s*\d+\.\s+)/, '').trim();
                                if (!content) return null;
                                return (
                                    <li key={lIdx}>
                                        <RenderBold text={content} />
                                    </li>
                                );
                            })}
                        </ul>
                    );
                }
                
                // Párrafo normal con soporte para negritas
                return (
                    <p key={pIdx} className="mb-3">
                        <RenderBold text={trimmed} />
                    </p>
                );
            })}
        </>
    );
}

/**
 * Renderiza texto con negritas (**texto** → <strong>texto</strong>)
 */
function RenderBold({ text }) {
    if (!text) return null;
    
    // Patrón para detectar **texto** o __texto__
    const parts = text.split(/(\*\*[^*]+\*\*|__[^_]+__)/g);
    
    return (
        <>
            {parts.map((part, idx) => {
                // Si es un patrón de negrita
                if (/^\*\*[^*]+\*\*$/.test(part)) {
                    const content = part.slice(2, -2);
                    return <strong key={idx} className="font-semibold">{content}</strong>;
                }
                if (/^__[^_]+__$/.test(part)) {
                    const content = part.slice(2, -2);
                    return <strong key={idx} className="font-semibold">{content}</strong>;
                }
                // Texto normal - preservar saltos de línea dentro del párrafo
                return part.split('\n').map((line, lineIdx, arr) => (
                    <span key={`${idx}-${lineIdx}`}>
                        {line}
                        {lineIdx < arr.length - 1 && <br />}
                    </span>
                ));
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

        // ✅ FIX Bug #5: Separar texto de fuentes
        // Si el texto tiene la sección "---\n**Fuentes:**\n", quitarla
        let mainText = text;
        let extractedSources = sources || [];

        // Detectar si el backend incluyó fuentes en el texto
        const sourcesMarker = "\n\n---\n**Fuentes:**\n";
        if (text.includes(sourcesMarker)) {
            const parts = text.split(sourcesMarker);
            mainText = parts[0].trim();
            
            // Extraer fuentes del texto si no vienen en prop
            if (!extractedSources.length && parts[1]) {
                extractedSources = parts[1]
                    .split("\n")
                    .filter(line => line.trim() && /^\d+\./.test(line.trim()))
                    .map(line => line.replace(/^\d+\.\s*/, "").trim());
            }
        }

        return (
            <div className={`flex mb-6 px-4 ${isWelcome ? "justify-center" : "justify-start"}`}>
                <div 
                    className={`max-w-[75%] ${isWelcome ? "text-center" : ""}`}
                    style={{
                        color: "var(--ai-text)",
                        lineHeight: "1.55",
                        fontSize: "0.97rem",
                    }}
                >
                    {isWelcome ? (
                        <p className="leading-relaxed">{mainText}</p>
                    ) : (
                        <FormattedText text={mainText} />
                    )}
                    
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
