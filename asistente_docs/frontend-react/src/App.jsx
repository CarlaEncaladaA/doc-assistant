import { useState } from "react";
import Sidebar from "./components/Sidebar";
import ChatPanel from "./components/ChatPanel";

export default function App() {
  const [messages, setMessages] = useState([]);

  const addMessage = (msg) => {
    setMessages((prev) => [...prev, msg]);
  };

  return (
    <div className="min-h-screen flex bg-[#121212] text-white">

      {/* SIDEBAR IZQUIERDO*/}
      <Sidebar />

      {/* CHAT PRINCIPAL */}
      <main className="flex-1 flex flex-col h-screen overflow-hidden">
        <ChatPanel messages={messages} addMessage={addMessage} />
      </main>

    </div>
  );
}