import { useState } from "react";
import { BrowserRouter, Routes, Route, NavLink } from "react-router-dom";
import ChatWindow from "./components/ChatWindow";
import AdminDashboard from "./components/AdminDashboard";
import AgentMonitor from "./components/AgentMonitor";
import type { Message } from "./types/chat";

export default function App() {
  const [messages, setMessages] = useState<Message[]>([
    {
      id: "0",
      role: "assistant",
      content: "你好！我是小商，你的专属电商智能助手 🛒\n有什么可以帮到你的吗？",
      timestamp: new Date(),
    },
  ]);

  return (
    <BrowserRouter>
      <div className="app-container">
        <header className="app-header">
          <h1>🛒 电商智能客服</h1>
          <span className="app-subtitle">小商 AI 助手</span>
          <nav className="app-nav">
            <NavLink to="/" end className={({ isActive }) => isActive ? "nav-link active" : "nav-link"}>
              对话
            </NavLink>
            <NavLink to="/admin" className={({ isActive }) => isActive ? "nav-link active" : "nav-link"}>
              看板
            </NavLink>
            <NavLink to="/monitor" className={({ isActive }) => isActive ? "nav-link active" : "nav-link"}>
              监控
            </NavLink>
          </nav>
        </header>
        <Routes>
          <Route path="/" element={<ChatWindow messages={messages} setMessages={setMessages} />} />
          <Route path="/admin" element={<AdminDashboard />} />
          <Route path="/monitor" element={<AgentMonitor />} />
        </Routes>
      </div>
    </BrowserRouter>
  );
}
