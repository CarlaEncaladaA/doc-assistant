import { useState, useEffect } from "react";
import Sidebar from "./components/layout/Sidebar";
import Home from "./pages/Home";

export default function App() {
  // Detectar tema guardado o usar tema del sistema
  const getInitialTheme = () => {
    /*const saved = localStorage.getItem("theme");
    if (saved) return saved;*/
    localStorage.removeItem("theme");
    // Siempre iniciar en modo claro
    return "light";

    const prefersDark = window.matchMedia("(prefers-color-scheme: dark)").matches;
    return prefersDark ? "dark" : "light";
  };

  const [theme, setTheme] = useState(getInitialTheme);

  // Aplicar clase global dark/light
  useEffect(() => {
    if (theme === "dark") {
      document.documentElement.classList.add("dark");
    } else {
      document.documentElement.classList.remove("dark");
    }

    // Guardar preferencia
    localStorage.setItem("theme", theme);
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
