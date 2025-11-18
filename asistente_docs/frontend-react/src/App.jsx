import { useState, useEffect } from "react";
import Sidebar from "./components/Sidebar";
import Home from "./pages/Home";

export default function App() {
  const [theme, setTheme] = useState("dark");

  // Aplicar clase global dark/light
  useEffect(() => {
    if (theme === "dark") {
      document.documentElement.classList.add("dark");
    } else {
      document.documentElement.classList.remove("dark");
    }
  }, [theme]);

  const toggleTheme = () => {
    setTheme(prev => (prev === "dark" ? "light" : "dark"));
  };

  return (
    <div className="min-h-screen flex bg-gray-100 dark:bg-[#0f0f0f] text-black dark:text-white">
      <Sidebar theme={theme} />

      <main className="flex-1">
        <Home theme={theme} onToggleTheme={toggleTheme} />
      </main>
    </div>
  );
}