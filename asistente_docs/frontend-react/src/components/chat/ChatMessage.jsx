export default function ChatMessage({ type, text }) {
    const isUser = type === "user";
    const isDocument = type === "document";
    const isError = type === "error";
    const isAI = type === "ai";

  // 📌 Mensaje del usuario → burbuja derecha
    if (isUser) {
        return (
        <div className="flex justify-end mb-3 px-4">
            <div className="bg-[#2a2a2a] text-white px-4 py-2 rounded-2xl shadow-lg max-w-[55%]">
            {text}
            </div>
        </div>
        );
    }

    // 📌 Documento cargado → burbuja izquierda semi-transparente
    if (isDocument) {
        return (
        <div className="flex justify-start mb-3 px-4">
            <div className="bg-white/10 backdrop-blur-md text-gray-200 px-4 py-2 rounded-2xl border border-white/10 max-w-[60%]">
            📄 {text}
            </div>
        </div>
        );
    }

    // 📌 Error → mini tarjeta
    if (isError) {
        return (
        <div className="flex justify-start mb-4 px-4">
            <div className="bg-[#3a1f1f] border border-red-700/40 text-red-300 px-4 py-2 rounded-xl shadow max-w-[70%]">
            ❌ {text}
            </div>
        </div>
        );
    }

    // 📌 Respuesta del modelo → sin burbuja
    if (isAI) {
        return (
        <div className="flex justify-start mb-6 px-4">
            <p className="text-gray-300 leading-relaxed max-w-[75%]">
            {text}
            </p>
        </div>
        );
    }

    return null;
}