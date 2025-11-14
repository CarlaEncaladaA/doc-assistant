import UploadDocument from "./UploadDocument";
import DocumentsList from "./DocumentsList";

export default function Sidebar() {
    return (
        <aside className="w-80 h-full border-r bg-white p-6 overflow-y-auto space-y-6">

        {/* Conexión Carpeta */}
        <section className="bg-gray-100 border rounded-lg p-4">
            <h2 className="text-lg font-semibold text-gray-800">
            Conexión con carpeta de PDFs
            </h2>
            <p className="text-sm text-gray-600 mt-1">
            Funcionalidad pendiente de habilitar.
            </p>
        </section>

        {/* Cargar Documento */}
        <UploadDocument />

        {/* Documentos Cargados */}
        <DocumentsList />

        {/* Chats Previos */}
        <section className="bg-gray-100 border rounded-lg p-4">
            <h2 className="text-lg font-semibold text-gray-800">Chats previos</h2>
            <p className="text-sm text-gray-600 mt-1">
            No existen chats registrados.
            </p>
        </section>

        </aside>
    );
}