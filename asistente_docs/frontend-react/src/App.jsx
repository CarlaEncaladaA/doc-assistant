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

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem("theme", theme);
  }, [theme]);

  const toggleTheme = () => {
    setTheme((prev) => (prev === "light" ? "dark" : "light"));
  };

  const handleNewChat = () => {
    setChatKey((k) => k + 1);
    setView("chat");
  };

  return (
    <div className="flex h-screen w-screen overflow-hidden">
      <Sidebar
        onNewChat={handleNewChat}
        onOpenWorkspace={() => setView("workspace")}
        onOpenSettings={() => setView("settings")}
        activeView={view}
      />

      <main className="flex-1 h-screen overflow-hidden bg-[var(--bg-main)]">
        {view === "chat" && <Home chatKey={chatKey} />}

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