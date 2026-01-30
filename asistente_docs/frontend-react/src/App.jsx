//frontend-react/src/App.jsx

import { useState, useEffect } from "react";
import { Routes, Route, useNavigate, useParams, Navigate } from "react-router-dom";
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
  const [sidebarRefreshToken, setSidebarRefreshToken] = useState(0);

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

  // ChatPage component inside App
  function ChatPage() {
    const { chatId } = useParams();
    const navigate = useNavigate();

    const handleChatCreated = (newChatId) => {
      navigate(`/${newChatId}`);
      setSidebarRefreshToken((v) => v + 1);
    };

    const handleChatUpdatedLocal = () => {
      setSidebarRefreshToken((v) => v + 1);
    };

    return (
      <Home
        chatId={chatId === "new" ? null : chatId}
        onChatCreated={handleChatCreated}
        onChatUpdated={handleChatUpdatedLocal}
      />
    );
  }


  // ───────────────────────────────────────────────
  //Render
  // ───────────────────────────────────────────────
  return (
    <div
      className="flex h-screen overflow-hidden"
      style={{
        background: "var(--bg-main)",
        color: "var(--text-main)",
      }}
    >
      <Sidebar
        onOpenSettings={() => setView("settings")}
        refreshToken={sidebarRefreshToken}
      />

      <main className="flex flex-col flex-1 h-full overflow-hidden">
        {view === "settings" ? (
          <SettingsPage
            theme={theme}
            onToggleTheme={toggleTheme}
            onBack={() => setView("chat")}
          />
        ) : (
          <Routes>
            <Route path="/" element={<Navigate to="/new" replace />} />
            <Route path="/new" element={<ChatPage />} />
            <Route path="/:chatId" element={<ChatPage />} />
          </Routes>
        )}
      </main>
    </div>
  );
}