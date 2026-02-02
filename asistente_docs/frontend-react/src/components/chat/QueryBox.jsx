//frontend-react/src/components/chat/QueryBox.jsx

/**
 * QueryBox Component - Message input and document upload interface
 */

import { useState, useEffect, useRef } from "react";
import { flushSync } from "react-dom";
import { Plus, Send, FileText, FolderOpen } from "lucide-react";
import UploadDocument from "../documents/UploadDocument";
import ModalPDF from "../documents/ModalPDF";
import ConnectFolderModal from "../documents/ConnectFolderModal";
import { useApi } from "../../hooks/useApi";

const API_BASE = import.meta.env.VITE_API_URL || "http://localhost:8000";

const persistMessage = async (chatId, type, text) => {
  if (!chatId) return;
  try {
    await fetch(`${API_BASE}/chats/${chatId}/messages`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ type, text }),
    });
  } catch (err) {
    console.error("Error persisting message:", err);
  }
};

export default function QueryBox({
  onSend,
  chatId,
  disabled,
  onDocumentsUpdated,
  ensureChat
}) {
  const { queryDocuments, uploadDocument, listChatDocuments } = useApi();

  const isSubmittingRef = useRef(false);

  // Consolidated state
  const [state, setState] = useState({
    question: "",
    showMenu: false,
    showUpload: false,
    showFolderModal: false,
    loading: false,
    pendingDocs: 0,
    folderChatId: null,
    cachedDocs: []
  });

  const canInteract = !disabled && !state.loading && state.pendingDocs === 0;

  useEffect(() => {
    if (!chatId) {
      setState(prev => ({ ...prev, cachedDocs: [] }));
      return;
    }

    const loadDocs = async () => {
      try {
        const chatDocs = await listChatDocuments(chatId);
        const docIds = (chatDocs.documents || [])
          .map((doc) => doc.document_id || doc.doc_id || doc.id)
          .filter(Boolean);

        setState(prev => ({ ...prev, cachedDocs: docIds }));
      } catch (err) {
        console.error("Error loading cached docs:", err);
        setState(prev => ({ ...prev, cachedDocs: [] }));
      }
    };

    loadDocs();
  }, [chatId, listChatDocuments]);

  const getEffectiveChatId = async (source = "user", firstText = "") => {
    if (chatId) return chatId;

    if (typeof ensureChat !== "function") return null;

    try {
      return await ensureChat({ source, firstText, navigateOnCreate: false });
    } catch (err) {
      console.error("Error creating chat:", err);
      return null;
    }
  };

  const sendMessage = (type, text, chatId) => {
    flushSync(() => onSend({ type, text, chatId }));
    persistMessage(chatId, type, text);
  };

  const send = async (e) => {
    e.preventDefault(); // Always prevent default form submission
    const trimmed = state.question.trim();
    if (!trimmed || isSubmittingRef.current) return;

    isSubmittingRef.current = true;

    try {
      const effectiveChatId = await getEffectiveChatId("user", trimmed);
      if (!effectiveChatId) return;

      setState(prev => ({ ...prev, question: "" }));
      await sendMessage("user", trimmed, effectiveChatId);

      const hasDocs = state.cachedDocs.length > 0 || state.pendingDocs > 0;

      if (!hasDocs) {
        const errorText = "⚠️ No hay documentos cargados. Por favor, sube un PDF o conecta una carpeta primero.";
        await sendMessage("error", errorText, effectiveChatId);
        return;
      }

      if (state.pendingDocs > 0) {
        const pendingText = `Aún estoy procesando ${state.pendingDocs} documento(s). Espera a que termine y vuelve a preguntar.`;
        await sendMessage("system", pendingText, effectiveChatId);
        return;
      }

      setState(prev => ({ ...prev, loading: true }));

      try {
        const data = await queryDocuments(effectiveChatId, trimmed, state.cachedDocs);
        onSend({
          type: "ai",
          text: data.answer || "Sin respuesta generada.",
          sources: data.sources || [],
          chatId: effectiveChatId
        });
      } catch (err) {
        console.error("Error querying documents:", err);
        const errorText = err.message || "No se pudo conectar al servidor.";
        await sendMessage("error", errorText, effectiveChatId);
      } finally {
        setState(prev => ({ ...prev, loading: false }));
      }
    } catch (error) {
      console.error("Error in send function:", error);
      setState(prev => ({ ...prev, loading: false }));
    } finally {
      isSubmittingRef.current = false;
    }
  };

  const uploadPDF = async (file) => {
    if (!file) return;

    const effectiveChatId = await getEffectiveChatId("document", `Documento: ${file.name}`);
    if (!effectiveChatId) return;

    setState(prev => ({ ...prev, loading: true, pendingDocs: prev.pendingDocs + 1 }));

    flushSync(() => {
      onSend({
        type: "ai",
        text: `📄 Procesando "${file.name}": Extrayendo texto → Creando chunks → Generando embeddings → Indexando en FAISS...`,
        chatId: effectiveChatId,
      });
    });

    try {
      const data = await uploadDocument(effectiveChatId, file);
      const docId = data.document_id || data.doc_id || data.id;

      if (!docId) {
        flushSync(() => onSend({ type: "error", text: "El servidor no devolvió document_id.", chatId: effectiveChatId }));
        return;
      }

      setState(prev => ({
        ...prev,
        cachedDocs: [...prev.cachedDocs, docId],
        pendingDocs: Math.max(0, prev.pendingDocs - 1)
      }));

      if (onDocumentsUpdated) onDocumentsUpdated();

      flushSync(() => {
        onSend({
          type: "ai",
          text: `Documento "${file.name}" listo.\n\nIndexación: PDF → Texto → ${data.chunks_created ?? "N"} chunks → Embeddings → FAISS`,
          chatId: effectiveChatId,
        });
      });
    } catch (err) {
      setState(prev => ({ ...prev, pendingDocs: Math.max(0, prev.pendingDocs - 1) }));
      console.error("Error uploading document:", err);
      flushSync(() => onSend({ type: "error", text: err.message || "No se pudo conectar al servidor.", chatId: effectiveChatId }));
    } finally {
      setState(prev => ({ ...prev, loading: false, showUpload: false, showMenu: false }));
    }
  };

  const connectFolder = async () => {
    const effectiveChatId = await getEffectiveChatId("document");
    if (!effectiveChatId) return;

    setState(prev => ({ ...prev, folderChatId: effectiveChatId }));

    await new Promise(resolve => setTimeout(resolve, 50));
    setState(prev => ({ ...prev, showFolderModal: true, showMenu: false }));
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
            onClick={() => canInteract && setState(prev => ({ ...prev, showMenu: !prev.showMenu }))}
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
          {state.showMenu && (
            <>
              <div className="fixed inset-0 z-40" onClick={() => setState(prev => ({ ...prev, showMenu: false }))} />
              <div
                className="absolute left-0 z-50 w-56 p-2 shadow-xl bottom-12 rounded-xl"
                style={{
                  background: "var(--bg-soft)",
                  border: "1px solid var(--border-soft)",
                }}
                onClick={(e) => e.stopPropagation()}
              >
                <button
                  type="button"
                  onClick={() => setState(prev => ({ ...prev, showUpload: true, showMenu: false }))}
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
        <div className="flex-1 flex items-center gap-2">
          <div className="flex-1 relative">
            <input
              type="text"
              className={`flex-1 bg-transparent outline-none placeholder-[var(--text-soft)] transition-opacity ${
                !canInteract ? 'opacity-60 cursor-not-allowed' : ''
              }`}
              placeholder={
                disabled
                  ? "Inicializando chat..."
                  : state.loading
                    ? "Procesando..."
                    : state.pendingDocs > 0
                      ? `Procesando ${state.pendingDocs} documento(s)...`
                      : !chatId
                        ? "¡Comienza subiendo un PDF o conectando una carpeta!"
                        : state.cachedDocs.length === 0
                          ? "Sube un PDF o conecta una carpeta para comenzar..."
                          : "Escribe tu mensaje aquí..."
              }
              disabled={!canInteract}
              value={state.question}
              onChange={(e) => setState(prev => ({ ...prev, question: e.target.value }))}
            />
            {/* Inline loader for input area */}
            {(state.loading || state.pendingDocs > 0) && (
              <div className="absolute right-2 top-1/2 transform -translate-y-1/2">
                <div className="w-4 h-4 border-2 border-blue-500 rounded-full border-t-transparent animate-spin"></div>
              </div>
            )}
          </div>

          {/* Status indicator */}
          {chatId && state.cachedDocs.length > 0 && !state.loading && state.pendingDocs === 0 && (
            <div className="flex items-center gap-1 text-xs text-green-600 dark:text-green-400">
              <div className="w-2 h-2 bg-green-500 rounded-full animate-pulse"></div>
              <span>Listo</span>
            </div>
          )}
        </div>

        {/* ENVIAR */}
        <button
          type="submit"
          disabled={!state.question.trim() || !canInteract}
          className="flex items-center justify-center w-10 h-10 transition rounded-full active:scale-95 disabled:opacity-50 disabled:cursor-not-allowed"
          style={{
            background: "var(--input-bg)",
            border: "1px solid var(--border-soft)",
          }}
        >
          {state.loading ? (
            <div className="w-4 h-4 border-2 border-current rounded-full border-t-transparent animate-spin"></div>
          ) : (
            <Send size={16} />
          )}
        </button>
      </form>

      {/* MODAL PDF */}
      <ModalPDF open={state.showUpload} onClose={() => setState(prev => ({ ...prev, showUpload: false }))}>
        <h2 className="flex items-center justify-center gap-2 mb-4 text-xl font-semibold text-center">
          PDF
        </h2>
        <UploadDocument onUploaded={uploadPDF} />

        {state.loading && (
          <div className="mt-4 flex items-center gap-3 text-sm text-[var(--text-soft)]">
            <div className="w-4 h-4 border-2 border-blue-500 rounded-full border-t-transparent animate-spin"></div>
            Procesando documento...
          </div>
        )}
      </ModalPDF>

      {/* MODAL — conectar carpeta */}
      <ConnectFolderModal
        isOpen={state.showFolderModal}
        chatId={state.folderChatId || chatId}
        onClose={() => setState(prev => ({ ...prev, showFolderModal: false }))}
        onConnected={(info) => {
          if (!info) return;
          const count = info.files_processed ?? info.filesProcessed ?? 0;

          if (state.folderChatId || chatId) {
            listChatDocuments(state.folderChatId || chatId).then((chatDocs) => {
              const docIds = (chatDocs.documents || [])
                .map((doc) => doc.document_id || doc.doc_id || doc.id)
                .filter(Boolean);

              setState(prev => ({ ...prev, cachedDocs: docIds }));
            });
          }

          onSend({
            type: "system",
            text: `Carpeta conectada correctamente (${count} PDFs indexados).`,
            chatId: state.folderChatId || chatId
          });

          if (onDocumentsUpdated) onDocumentsUpdated();
        }}
      />
    </>
  );
}
