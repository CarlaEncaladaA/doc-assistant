import Sidebar from "./components/Sidebar";
import QueryPanel from "./components/QueryPanel";

export default function App() {
  return (
    <div className="flex h-screen bg-gray-50">
      {/* Sidebar */}
      <Sidebar />

      {/* Main Content */}
      <main className="flex-1 overflow-y-auto p-10">
        <QueryPanel />
      </main>
    </div>
  );
}
