//frontend-react/src/components/chat/QueryBox.jsx

/**
 * QueryBox Component - ALL BUGS FIXED
 * 
 * ✅ Bug A/B: Mensajes se persisten inmediatamente al backend
 * ✅ Bug #7: Modal no se cierra automáticamente al crear chat
 */

import { useState, useEffect, useRef } from "react";
import { flushSync } from "react-dom";
import { Plus, Send, FileText, FolderOpen } from "lucide-react";
import UploadDocument from "../documents/UploadDocument";
import ModalPDF from "../documents/ModalPDF";
import ConnectFolderModal from "../documents/ConnectFolderModal";
import { useApi } from "../../hooks/useApi";

const API_BASE = import.meta.env.VITE_API_URL || "http://localhost:8000";

// ✅ FIX Bug A/B: Helper to persist messages to backend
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
  const [question, setQuestion] = useState("");
  const [showMenu, setShowMenu] = useState(false);
  const [showUpload, setShowUpload] = useState(false);
  const [showFolderModal, setShowFolderModal] = useState(false);
  const [loading, setLoading] = useState(false);
  const [pendingDocs, setPendingDocs] = useState(0);
  const [folderChatId, setFolderChatId] = useState(null);

  const [cachedDocs, setCachedDocs] = useState([]);
  const cachedDocsRef = useRef([]);

  const canInteract = !disabled;

  useEffect(() => {
    if (!chatId) {
      setCachedDocs([]);
      cachedDocsRef.current = [];
      return;
    }

    const loadDocs = async () => {
      try {
        const chatDocs = await listChatDocuments(chatId);
        const docIds = (chatDocs.documents || [])
          .map((doc) => doc.document_id || doc.doc_id || doc.id)
          .filter(Boolean);
        
        setCachedDocs(docIds);
        cachedDocsRef.current = docIds;
      } catch (err) {
        console.error("Error loading cached docs:", err);
        setCachedDocs([]);
        cachedDocsRef.current = [];
      }
    };

    loadDocs();
  }, [chatId, listChatDocuments]);

  // =============================
  //   ENVIAR MENSAJE NORMAL
  // =============================
  const send = async (e) => {
    e?.preventDefault();
    const trimmed = question.trim();
    if (!trimmed) return;

    // ✅ FIX Bug A/B: Crear chat PRIMERO, ANTES de validar
    let effectiveChatId = chatId;
    
    if (!effectiveChatId && typeof ensureChat === "function") {
      try {
        effectiveChatId = await ensureChat({ 
          source: "user", 
          firstText: trimmed, 
          navigateOnCreate: true 
        });
      } catch (err) {
        console.error("Error creating chat:", err);
        return;
      }
    }

    if (!effectiveChatId) {
      console.error("Could not create or get chat ID");
      return;
    }

    // ✅ FIX Bug A/B: Mostrar mensaje del usuario localmente Y persistir en backend
    flushSync(() => {
      onSend({ type: "user", text: trimmed, chatId: effectiveChatId });
    });
    setQuestion("");
    
    // Persistir mensaje del usuario en backend inmediatamente
    await persistMessage(effectiveChatId, "user", trimmed);

    // ✅ FIX Bug A/B: Validar DESPUÉS de guardar mensaje
    const hasDocs = cachedDocsRef.current.length > 0 || pendingDocs > 0;

    if (!hasDocs) {
      const errorText = "⚠️ No hay documentos cargados. Por favor, sube un PDF o conecta una carpeta primero.";
      
      // Mostrar alerta localmente
      flushSync(() => {
        onSend({
          type: "error",
          text: errorText,
          chatId: effectiveChatId,
        });
      });
      
      // ✅ FIX Bug A/B: Persistir el error en backend para que aparezca al volver
      await persistMessage(effectiveChatId, "error", errorText);
      return;
    }

    // Si hay PDFs en procesamiento
    if (pendingDocs > 0) {
      const pendingText = `Aún estoy procesando ${pendingDocs} documento(s). Espera a que termine y vuelve a preguntar.`;
      
      flushSync(() => {
        onSend({
          type: "system",
          text: pendingText,
          chatId: effectiveChatId,
        });
      });
      
      // Persistir en backend
      await persistMessage(effectiveChatId, "system", pendingText);
      return;
    }

    // Proceder con query
    setLoading(true);

    try {
      const docIds = cachedDocsRef.current;
      // ✅ FIX Bug A/B: El backend NO guardará el mensaje del usuario porque ya lo hicimos arriba
      const data = await queryDocuments(effectiveChatId, trimmed, docIds);
      
      // Backend ya procesó las fuentes al final
      onSend({ 
        type: "ai", 
        text: data.answer || "Sin respuesta generada.",
        sources: data.sources || [],
        chatId: effectiveChatId 
      });
    } catch (err) {
      console.error("Error querying documents:", err);
      
      const errorText = err.message || "No se pudo conectar al servidor.";
      
      flushSync(() => {
        onSend({
          type: "error",
          text: errorText,
          chatId: effectiveChatId,
        });
      });
      
      // Persistir error
      await persistMessage(effectiveChatId, "error", errorText);
    } finally {
      setLoading(false);
    }
  };

  // =============================
  //   SUBIR PDF REAL
  // =============================
  const uploadPDF = async (file) => {
    if (!file) return;

    // ✅ Crear chat sin navegación para evitar recarga de página
    let effectiveChatId = chatId;
    
    if (!effectiveChatId && typeof ensureChat === "function") {
      effectiveChatId = await ensureChat({ 
        source: "document", 
        firstText: `Documento: ${file.name}`,
        navigateOnCreate: false  // ✅ No navegar - evita recarga
      });
    }

    if (!effectiveChatId) return;

    setLoading(true);
    setPendingDocs((prev) => prev + 1);

    // ✅ Mostrar feedback de procesamiento INMEDIATAMENTE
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
        flushSync(() => {
          onSend({ 
            type: "error", 
            text: "El servidor no devolvió document_id.", 
            chatId: effectiveChatId 
          });
        });
        return;
      }

      setCachedDocs((prev) => [...prev, docId]);
      cachedDocsRef.current = [...cachedDocsRef.current, docId];

      if (onDocumentsUpdated) onDocumentsUpdated();

      setPendingDocs((prev) => Math.max(0, prev - 1));
      
      // ✅ Mostrar confirmación con flushSync
      flushSync(() => {
        onSend({
          type: "ai",
          text: `Documento "${file.name}" listo.\n\nIndexación: PDF → Texto → ${data.chunks_created ?? "N"} chunks → Embeddings → FAISS`,
          chatId: effectiveChatId,
        });
      });
    } catch (err) {
      setPendingDocs((prev) => Math.max(0, prev - 1));
      console.error("Error uploading document:", err);
      
      flushSync(() => {
        onSend({ 
          type: "error", 
          text: err.message || "No se pudo conectar al servidor.", 
          chatId: effectiveChatId 
        });
      });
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
    // ✅ FIX Bug #7: Crear chat ANTES de abrir modal
    let effectiveChatId = chatId;
    
    if (!effectiveChatId && typeof ensureChat === "function") {
      try {
        effectiveChatId = await ensureChat({ 
          source: "document", 
          navigateOnCreate: true 
        });
      } catch (err) {
        console.error("Error creating chat:", err);
        return;
      }
    }

    if (!effectiveChatId) return;

    setFolderChatId(effectiveChatId);
    
    // ✅ FIX Bug #7: Pequeño delay para asegurar que el chat se creó
    await new Promise(resolve => setTimeout(resolve, 50));
    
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
              <div
                className="fixed inset-0 z-40"
                onClick={() => setShowMenu(false)}
              />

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

          if (folderChatId || chatId) {
            listChatDocuments(folderChatId || chatId).then((chatDocs) => {
              const docIds = (chatDocs.documents || [])
                .map((doc) => doc.document_id || doc.doc_id || doc.id)
                .filter(Boolean);
              
              setCachedDocs(docIds);
              cachedDocsRef.current = docIds;
            });
          }

          onSend({
            type: "system",
            text: `Carpeta conectada correctamente (${count} PDFs indexados).`,
            chatId: folderChatId || chatId
          });

          if (onDocumentsUpdated) onDocumentsUpdated();
          
          // ✅ FIX Bug #7: NO cerrar modal automáticamente
          // El usuario lo cierra con el botón X
        }}
      />
    </>
  );
}
