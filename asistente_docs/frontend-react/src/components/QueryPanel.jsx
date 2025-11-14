import QueryBox from "./QueryBox";

export default function QueryPanel() {
    return (
        <div className="max-w-4xl mx-auto space-y-6">

        <section className="bg-white border rounded-lg shadow-sm p-6">
            <h2 className="text-xl font-semibold text-gray-800">Hacer Consulta</h2>
            <p className="text-sm text-gray-600 mb-4">
            Consulta el documento seleccionado o cualquier texto relevante.
            </p>

            <QueryBox />
        </section>

        </div>
    );
}