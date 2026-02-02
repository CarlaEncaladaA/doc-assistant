//frontend-react/src/components/chat/ChatMessage.jsx

/**
 * ChatMessage Component - Message display with formatting
 */

import SourcesCitation from "./SourcesCitation";

function FormattedText({ text }) {
    if (!text) return null;

    const paragraphs = text.split(/\n\n+/).filter(p => p.trim());

    return (
        <>
            {paragraphs.map((paragraph, idx) => {
                // Verificar si es una lista (empieza con - o número)
                const lines = paragraph.split('\n');
                const isListBlock = lines.every(line => 
                    /^(\s*[-•*]\s+|\s*\d+\.\s+)/.test(line) || !line.trim()
                );
                
                if (isListBlock) {
                    return (
                        <ul key={idx} className="list-disc list-inside mb-3 space-y-1">
                            {lines.map((item, itemIdx) => {
                                const content = item.replace(/^(\s*[-•*]\s+|\s*\d+\.\s+)/, '').trim();
                                if (!content) return null;
                                return (
                                    <li key={itemIdx} className="text-inherit">
                                        <RenderBold text={content} />
                                    </li>
                                );
                            })}
                        </ul>
                    );
                }
                
                // Renderizar como párrafo normal con soporte para negritas
                return (
                    <p key={idx} className="mb-3 last:mb-0">
                        <RenderBold text={paragraph} />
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

    // User message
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

    // Document message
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

    // Error message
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

    // AI response
    if (isAI) {
        const welcomeText =
            "¡Hola! Pregunta sobre tus PDFs o conecta una carpeta para analizarlos.";

        const isWelcome = text === welcomeText;

        let mainText = text;
        let extractedSources = sources || [];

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
                    {!isWelcome && extractedSources.length > 0 && (
                        <SourcesCitation sources={extractedSources} />
                    )}
                </div>
            </div>
        );
    }

    return null;
}
