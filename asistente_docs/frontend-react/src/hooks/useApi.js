// frontend-react/src/hooks/useApi.js

import { useCallback } from 'react';

const API_BASE = import.meta.env.VITE_API_URL || "http://localhost:8000";

if (!API_BASE) {
  console.error('VITE_API_URL is not configured');
}

// Simple error handler
const handleApiError = (error, context) => {
  console.error(`API Error in ${context}:`, error);
  throw error;
};

// Generic fetch wrapper
const apiRequest = async (url, options = {}) => {
  try {
    const response = await fetch(`${API_BASE}${url}`, {
      headers: {
        'Content-Type': 'application/json',
        ...options.headers,
      },
      ...options,
    });

    if (!response.ok) {
      const errorData = await response.json().catch(() => ({}));
      throw new Error(errorData.detail || errorData.error || `HTTP ${response.status}`);
    }

    return await response.json();
  } catch (error) {
    handleApiError(error, url);
  }
};

// File upload wrapper
const apiUpload = async (url, formData) => {
  try {
    const response = await fetch(`${API_BASE}${url}`, {
      method: 'POST',
      body: formData,
    });

    if (!response.ok) {
      const errorData = await response.json().catch(() => ({}));
      throw new Error(errorData.detail || errorData.error || `HTTP ${response.status}`);
    }

    return await response.json();
  } catch (error) {
    handleApiError(error, url);
  }
};

export const useApi = () => {
  // Chat operations
  const createChat = useCallback(async (title = 'Nuevo chat') => {
    return apiRequest('/chats', {
      method: 'POST',
      body: JSON.stringify({ title }),
    });
  }, []);

  const listChats = useCallback(async () => {
    return apiRequest('/chats');
  }, []);

  const getChat = useCallback(async (chatId) => {
    return apiRequest(`/chats/${chatId}`);
  }, []);

  const renameChat = useCallback(async (chatId, title) => {
    return apiRequest(`/chats/${chatId}`, {
      method: 'PATCH',
      body: JSON.stringify({ title }),
    });
  }, []);

  const deleteChat = useCallback(async (chatId) => {
    return apiRequest(`/chats/${chatId}`, {
      method: 'DELETE',
    });
  }, []);

  // Document operations
  const uploadDocument = useCallback(async (chatId, file) => {
    const formData = new FormData();
    formData.append('file', file);
    return apiUpload(`/chats/${chatId}/documents/upload`, formData);
  }, []);

  const listChatDocuments = useCallback(async (chatId) => {
    return apiRequest(`/chats/${chatId}/documents`);
  }, []);

  const queryDocuments = async (chatId, question, docIds = [], k = undefined) => {
    const payload = { question, doc_ids: docIds };
    if (k) payload.k = k;

    return apiRequest(`/chats/${chatId}/documents/query`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  };

  const deleteDocument = useCallback(async (chatId, docId) => {
    return apiRequest(`/chats/${chatId}/documents/${docId}`, {
      method: 'DELETE',
    });
  }, []);

  // Document status checking (for polling)
  // const getDocumentStatus = useCallback(async (docId) => {
  //   return apiRequest(`/documents/${docId}/status`);
  // }, []);

  // General documents (not chat-specific)
  const listAllDocuments = useCallback(async () => {
    return apiRequest('/documents');
  }, []);

  // Folder connection
  const connectFolder = useCallback(async (chatId, folderPath) => {
    return apiRequest(`/chats/${chatId}/connect-folder`, {
      method: 'POST',
      body: JSON.stringify({ folder_path: folderPath }),
    });
  }, []);

  // General upload (if different from chat-specific)
  const uploadFile = useCallback(async (file) => {
    const formData = new FormData();
    formData.append('file', file);
    return apiUpload('/upload', formData);
  }, []);

  // Health check
  const healthCheck = useCallback(async () => {
    return apiRequest('/health');
  }, []);

  return {
    // Chat
    createChat,
    listChats,
    getChat,
    renameChat,
    deleteChat,
    // Documents
    uploadDocument,
    listChatDocuments,
    queryDocuments,
    deleteDocument,
    // General
    listAllDocuments,
    // Other
    connectFolder,
    uploadFile,
    healthCheck,
  };
};