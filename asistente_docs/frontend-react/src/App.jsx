import { useState, useEffect } from "react";
import Sidebar from "./components/layout/Sidebar";
import Home from "./pages/Home";
import SettingsPage from "./pages/Settings";

export default function App() {
  const getInitialTheme = () => {
    const saved = localStorage.getItem("theme");
    return saved === "dark" ? "dark" : "light";
  };

  const [theme, setTheme] = useState(getInitialTheme);
  const [view, setView] = useState("chat"); // chat | settings

  const [chatKey, setChatKey] = useState(0);
  const [activeChatId, setActiveChatId] = useState(null);

  const [chatsVersion, setChatsVersion] = useState(0);
  const [newChatTitle, setNewChatTitle] = useState(null); //  para pasar nombre al crear chat

    // ───────────────────────────────────────────────
  // Tema claro/oscuro
  // ───────────────────────────────────────────────
  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem("theme", theme);
  }, [theme]);

  const toggleTheme = () => {
    setTheme((prev) => (prev === "dark" ? "light" : "dark"));
  };

  // ───────────────────────────────────────────────
  // Gestión de chats
  // ───────────────────────────────────────────────
  const handleNewChat = () => {
    // Save the current chat session (if needed, implement save logic here)
    console.log("Saving current chat session...");

    // Automatically create a new chat with a default name
    const defaultName = "Nuevo chat";
    setNewChatTitle(defaultName);

    localStorage.removeItem("chatId");

    setActiveChatId(null);
    setView("chat");
    setChatKey((prev) => prev + 1); // forces Home to create a new chat
  };

  const handleSelectChat = (chatId) => {
    setActiveChatId(chatId);
    setView("chat");
    setNewChatTitle(null); // opcional, para evitar residuos
  };

  const handleChatCreated = (chatId) => {
    setActiveChatId(chatId);
    setChatsVersion((prev) => prev + 1);
    setNewChatTitle(null); // ya se usó el título inicial
  };

  const handleChatUpdated = () => {
    // Se llama cuando se genera el título automático (primer mensaje)
    setChatsVersion((prev) => prev + 1);
  };

  // ───────────────────────────────────────────────
  // Efectos
  // ───────────────────────────────────────────────
  useEffect(() => {
    // Crear un nuevo chat automáticamente al cargar la app
    if (!activeChatId) {
      setNewChatTitle("Nuevo chat");
      setChatKey((prev) => prev + 1); // Fuerza la creación de un nuevo chat
    }
  }, []);

  // ───────────────────────────────────────────────
  //Render
  // ───────────────────────────────────────────────
  return (
    <div
      className="h-screen flex overflow-hidden" // pantalla completa, sin scroll global
      style={{
        background: "var(--bg-main)",
        color: "var(--text-main)",
      }}
    >
      <Sidebar
        onNewChat={handleNewChat}
        onOpenSettings={() => setView("settings")}
        activeView={view}
        activeChatId={activeChatId}
        onSelectChat={handleSelectChat}
        chatsVersion={chatsVersion}
      />

      <main className="flex-1 flex flex-col h-full overflow-hidden">
        {view === "chat" && (
          <Home
            chatKey={chatKey}
            selectedChatId={activeChatId}
            onChatCreated={handleChatCreated}
            onChatUpdated={handleChatUpdated}
            newChatTitle={newChatTitle} // 🔹 se pasa a Home
          />
        )}

        {view === "settings" && (
          <SettingsPage
            theme={theme}
            onToggleTheme={toggleTheme}
            onBack={() => setView("chat")}
          />
        )}
      </main>
    </div>
  );
}