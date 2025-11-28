import { useState, useEffect } from "react";
import Sidebar from "./components/layout/Sidebar";
import Home from "./pages/Home";
import SettingsPage from "./pages/Settings";
import Workspace from "./pages/Workspace";

export default function App() {
  const getInitialTheme = () => {
    const saved = localStorage.getItem("theme");
    return saved === "dark" ? "dark" : "light";
  };

  const [theme, setTheme] = useState(getInitialTheme);
  const [view, setView] = useState("chat"); // chat | workspace | settings

  const [chatKey, setChatKey] = useState(0);
  const [activeChatId, setActiveChatId] = useState(null);

  const [chatsVersion, setChatsVersion] = useState(0);

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem("theme", theme);
  }, [theme]);

  const toggleTheme = () => {
    setTheme((prev) => (prev === "dark" ? "light" : "dark"));
  };

  const handleNewChat = () => {
    setActiveChatId(null);
    setView("chat");
    setChatKey((prev) => prev + 1);
  };

  const handleSelectChat = (chatId) => {
    setActiveChatId(chatId);
    setView("chat");
    setChatKey((prev) => prev + 1);
  };

  const handleChatCreated = (chatId) => {
    setActiveChatId(chatId);
    setChatsVersion((prev) => prev + 1);
  };

  const handleChatUpdated = () => {
    // Se llama cuando se genera el título automático (primer mensaje)
    setChatsVersion((prev) => prev + 1);
  };

  return (
    <div
      className="h-screen flex overflow-hidden"   // ⬅️ pantalla completa, sin scroll global
      style={{
        background: "var(--bg-main)",
        color: "var(--text-main)",
      }}
    >
      <Sidebar
        onNewChat={handleNewChat}
        onOpenWorkspace={() => setView("workspace")}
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
          />
        )}

        {view === "workspace" && <Workspace />}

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