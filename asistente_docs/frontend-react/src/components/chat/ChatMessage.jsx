//frontend-react/src/components/chat/ChatMessage.jsx

/**
 * ChatMessage Component - FIXED VERSION
 * 
 * ✅ Bug #5: Separa respuesta de fuentes, muestra fuentes al final tipo Perplexity
 */

import SourcesCitation from "./SourcesCitation";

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
                <div className={`max-w-[75%] ${isWelcome ? "text-center" : ""}`}>
                    <p
                        className="leading-relaxed whitespace-pre-wrap mb-3"  // ✅ AGREGAR mb-3
                        style={{
                            color: "var(--ai-text)",
                            lineHeight: "1.55",
                            fontSize: "0.97rem",
                        }}
                    >
                        {mainText}
                    </p>
                    
                    {/* Fuentes al final con margen superior */}
                    {!isWelcome && extractedSources.length > 0 && (
                        <div className="mt-2">  // ✅ AGREGAR wrapper con margen
                            <SourcesCitation sources={extractedSources} />
                        </div>
                    )}
                </div>
            </div>
        );
    }

    return null;
}
