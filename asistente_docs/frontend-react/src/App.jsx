import { useState, useEffect } from "react";
import Sidebar from "./components/layout/Sidebar";
import Home from "./pages/Home";
import SettingsPage from "./pages/Settings";

export default function App() {
  const getInitialTheme = () => {
    localStorage.removeItem("theme");
    return "light";
  };

  const [theme, setTheme] = useState(getInitialTheme);
  const [view, setView] = useState("chat"); // chat | settings
  const [chatKey, setChatKey] = useState(0);

  useEffect(() => {
    if (theme === "dark") document.documentElement.classList.add("dark");
    else document.documentElement.classList.remove("dark");
    localStorage.setItem("theme", theme);
  }, [theme]);

  const toggleTheme = () => setTheme((prev) => (prev === "dark" ? "light" : "dark"));

  const newChat = () => {
    setChatKey((k) => k + 1);
    setView("chat");
  };

  return (
    <div
      className="min-h-screen flex"
      style={{ background: "var(--bg)", color: "var(--text)" }}
    >
      <Sidebar onNewChat={newChat} onOpenSettings={() => setView("settings")} />

      <main className="flex-1 h-screen overflow-hidden">
        {view === "chat" ? (
          <Home chatKey={chatKey} />
        ) : (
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