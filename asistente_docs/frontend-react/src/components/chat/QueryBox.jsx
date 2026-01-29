import { useState } from "react";
import { Plus, Send, FileText, FolderOpen } from "lucide-react";
import UploadDocument from "../documents/UploadDocument";
import ModalPDF from "../documents/ModalPDF";
import ConnectFolderModal from "../documents/ConnectFolderModal";
import { useApi } from "../../hooks/useApi";

export default function QueryBox({
  onSend,
  chatId,
  disabled,
  onDocumentsUpdated,
  ensureChat
}) {
  const { queryDocuments, uploadDocument, listChatDocuments } = useApi();
  const [question, setQuestion] = useState("");
  const [showMenu, setShowMenu] = useState(false);
  const [showUpload, setShowUpload] = useState(false);
  const [showFolderModal, setShowFolderModal] = useState(false);
  const [loading, setLoading] = useState(false);
  const [pendingDocs, setPendingDocs] = useState(0);
  const [folderChatId, setFolderChatId] = useState(null);

  const canInteract = !disabled;
  //const canInteract = !disabled && !!chatId;

  // =============================
  //   ENVIAR MENSAJE NORMAL
  // =============================
  const send = async (e) => {
    e?.preventDefault();
    const trimmed = question.trim();
    if (!trimmed) return;

    const effectiveChatId =
      chatId || (typeof ensureChat === "function"
        ? await ensureChat({ source: "user", firstText: trimmed, navigateOnCreate: true })
        : null);

    if (!effectiveChatId) return;

    // ✅ Si hay PDFs en procesamiento, no consultes todavía
    if (pendingDocs > 0) {
      onSend({
        type: "system",
        text: `Aún estoy procesando ${pendingDocs} documento(s). Espera a que termine y vuelve a preguntar.`,
        chatId: effectiveChatId,
      });
      return;
    }

    onSend({ type: "user", text: trimmed, chatId: effectiveChatId });
    setQuestion("");
    setLoading(true);

    //const chatDocs = await listChatDocuments(effectiveChatId);

    try {
      const chatDocs = await listChatDocuments(effectiveChatId);
      // = chatDocs.documents?.map((doc) => doc.document_id) || [];
      const docIds = (chatDocs.documents || [])
        .map((doc) => doc.document_id || doc.doc_id || doc.id)
        .filter(Boolean);

      const data = await queryDocuments(effectiveChatId, trimmed, docIds);
      onSend({ type: "ai", text: data.answer || "Sin respuesta generada.", chatId: effectiveChatId });
    } catch (err) {
      console.error("Error querying documents:", err);
      onSend({
        type: "error",
        text: err.message || "No se pudo conectar al servidor.",
        chatId: effectiveChatId,
      });
    } finally {
      setLoading(false);
    }
  };

  // =============================
  //   SUBIR PDF REAL
  // =============================
  const uploadPDF = async (file) => {
    if (!file) return;

    // ✅ crear chat si no existe (título “Nuevo chat”)
    const effectiveChatId =
      chatId || (typeof ensureChat === "function"
        ? await ensureChat({ source: "document", navigateOnCreate: false })
        : null);

    if (!effectiveChatId) return;

    setLoading(true);
    setPendingDocs((prev) => prev + 1);

    try {
      const data = await uploadDocument(effectiveChatId, file);
      const docId = data.document_id || data.doc_id || data.id;

      if (!docId) {
        onSend({ type: "error", text: "El servidor no devolvió document_id.", chatId: effectiveChatId });
        return;
      }

      onSend({
        type: "ai",
        text: `📄 Procesando "${file.name}": Extrayendo texto → Creando chunks → Generando embeddings → Indexando en FAISS...`,
        chatId: effectiveChatId,
      });

      if (onDocumentsUpdated) onDocumentsUpdated();

      setPendingDocs((prev) => Math.max(0, prev - 1));
      onSend({
        type: "ai",
        text: `Documento “${file.name}” listo.\n\nIndexación: PDF → Texto → ${data.chunks_created ?? "N"} chunks → Embeddings → FAISS`,
        chatId: effectiveChatId,
      });
    } catch (err) {
      setPendingDocs((prev) => Math.max(0, prev - 1));
      console.error("Error uploading document:", err);
      onSend({ type: "error", text: err.message || "No se pudo conectar al servidor.", chatId: effectiveChatId });
    } finally {
      setLoading(false);
      setShowUpload(false);
      setShowMenu(false);
    }
  };

  // =============================
  //   OPCIÓN: Conectar carpeta
  // =============================
  const connectFolder = async () => {
    const effectiveChatId =
      chatId || (typeof ensureChat === "function"
        ? await ensureChat({ source: "document", navigateOnCreate: false })
        : null);

    if (!effectiveChatId) return;

    setFolderChatId(effectiveChatId);
    setShowFolderModal(true);
    setShowMenu(false);
  };

  return (
    <>
      <form
        onSubmit={send}
        className="relative flex items-center w-full gap-3 px-4 py-3 rounded-full shadow-xl backdrop-blur-lg"
        style={{
          background: "var(--bg-soft)",
          color: "var(--text)",
          border: "1px solid var(--border-soft)",
          boxShadow: "var(--shadow-soft)",
        }}
      >
        {/* BOTÓN + */}
        <div className="relative">
          <button
            type="button"
            onClick={() => canInteract && setShowMenu((v) => !v)}
            disabled={!canInteract}
            className="flex items-center justify-center w-8 h-8 transition rounded-full disabled:opacity-50 disabled:cursor-not-allowed"
            style={{
              background: "var(--input-bg)",
              border: "1px solid var(--border-soft)",
            }}
          >
            <Plus size={18} />
          </button>

          {/* MENÚ */}
          {showMenu && (
            <>
              {/* Backdrop (click afuera cierra) */}
              <div
                className="fixed inset-0 z-40"
                onClick={() => setShowMenu(false)}
              />

              {/* Menú */}
              <div
                className="absolute left-0 bottom-12 z-50 w-56 p-2 shadow-xl rounded-xl"
                style={{
                  background: "var(--bg-soft)",
                  border: "1px solid var(--border-soft)",
                }}
                onClick={(e) => e.stopPropagation()}
              >
                <button
                  type="button"
                  onClick={() => { setShowUpload(true); setShowMenu(false); }}
                  className="flex items-center w-full gap-2 px-3 py-2 text-sm transition rounded-lg hover:opacity-80"
                >
                  <FileText size={16} />
                  Cargar PDF
                </button>

                <button
                  type="button"
                  onClick={connectFolder}
                  className="flex items-center w-full gap-2 px-3 py-2 text-sm transition rounded-lg hover:opacity-80"
                >
                  <FolderOpen size={16} />
                  Conectar carpeta
                </button>
              </div>
            </>
          )}
        </div>

        {/* INPUT */}
        <input
          type="text"
          className="flex-1 bg-transparent outline-none placeholder-[var(--text-soft)]"
          placeholder={
            disabled
              ? "Inicializando chat..."
              : loading
                ? "Procesando..."
                : pendingDocs > 0
                  ? `Procesando ${pendingDocs} documento(s)...`
                  : "Escribe tu mensaje aquí..."
          }
          disabled={!canInteract}
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
        />

        {/* ENVIAR */}
        <button
          type="submit"
          disabled={!question.trim() || !canInteract}
          className="flex items-center justify-center w-10 h-10 transition rounded-full active:scale-95 disabled:opacity-50 disabled:cursor-not-allowed"
          style={{
            background: "var(--input-bg)",
            border: "1px solid var(--border-soft)",
          }}
        >
          <Send size={16} />
        </button>
      </form>

      {/* MODAL PDF */}
      <ModalPDF open={showUpload} onClose={() => setShowUpload(false)}>
        <h2 className="flex items-center justify-center gap-2 mb-4 text-xl font-semibold text-center">
          PDF
        </h2>
        <UploadDocument onUploaded={uploadPDF} />

        {loading && (
          <div className="mt-4 flex items-center gap-3 text-sm text-[var(--text-soft)]">
            <div className="w-4 h-4 border-2 border-blue-500 rounded-full border-t-transparent animate-spin"></div>
            Procesando documento...
          </div>
        )}
      </ModalPDF>

      {/* MODAL — conectar carpeta */}
      <ConnectFolderModal
        isOpen={showFolderModal}
        chatId={folderChatId || chatId}
        onClose={() => setShowFolderModal(false)}
        onConnected={(info) => {
          if (!info) return;
          const count = info.files_processed ?? info.filesProcessed ?? 0;

          onSend({
            type: "system",
            text: `Carpeta conectada correctamente (${count} PDFs indexados).`,
            chatId: folderChatId || chatId
          });

          if (onDocumentsUpdated) onDocumentsUpdated(); // clave para ver docs al instante

        }}
      />
    </>
  );
}
