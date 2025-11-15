export default function MessageBubble({ msg }) {
    const base =
        "max-w-xl px-4 py-3 rounded-2xl text-sm shadow-lg backdrop-blur-md border border-white/10 animate-fadeSlide";

    if (msg.type === "user") {
        return (
        <div className="flex justify-end">
            <div className={`${base} bg-white/10 text-white`}>
            {msg.text}
            </div>
        </div>
        );
    }

    if (msg.type === "pdf") {
        return (
        <div className="flex justify-start">
            <div className={`${base} bg-[#1f1f1f]/70 text-gray-300`}>
            📄 {msg.text}
            </div>
        </div>
        );
    }

    return (
        <div className="flex justify-start">
        <div className={`${base} bg-[#1a1a1a]/80 text-gray-200`}>
            {msg.text}
        </div>
        </div>
    );
}