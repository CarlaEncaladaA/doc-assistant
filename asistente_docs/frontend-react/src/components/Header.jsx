export default function Header() {
    return (
        <header className="border-b bg-white px-6 py-4 shadow-sm flex items-center gap-3">
            <span className="text-3xl">🤖</span>
            <div>
                <h1 className="text-2xl font-semibold text-gray-800">
                    Asistente de Documentos
                </h1>
                <p className="text-gray-500 text-sm">
                    Sistema de consulta y gestión local de PDFs
                </p>
            </div>
        </header>
    );
}
