import { useState } from "react";
import { Plus, Send } from "lucide-react";

export default function ChatInput({ onSend, onAddPdf }) {
    const [text, setText] = useState("");

    const send = () => {
        if (!text.trim()) return;
        onSend(text);
        setText("");
    };

    return (
        <div className="border-t border-white/10 p-4 bg-[#121212]">
        <div className="flex items-center bg-[#1a1a1a]/90 backdrop-blur-lg border border-white/10 rounded-2xl px-4 py-3 shadow-xl">

            <button
            onClick={onAddPdf}
            className="p-2 rounded-lg hover:bg-white/10 transition"
            >
            <Plus className="w-5 h-5 text-gray-300" />
            </button>

            <input
            className="flex-1 bg-transparent outline-none ml-3 text-white placeholder-gray-500"
            placeholder="Escribe tu mensaje aquí..."
            value={text}
            onChange={(e) => setText(e.target.value)}
            />

            <button
            onClick={send}
            className="ml-3 p-2 rounded-lg hover:bg-white/10 transition"
            >
            <Send className="w-5 h-5 text-gray-300" />
            </button>
        </div>
        </div>
    );
}
