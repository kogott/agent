import ReactMarkdown from "react-markdown";
import type { Message } from "../types/chat";

export default function MessageBubble({ message }: { message: Message }) {
  const isUser = message.role === "user";

  return (
    <div className={`message ${isUser ? "user" : "assistant"}`}>
      <div className="message-avatar">{isUser ? "👤" : "🤖"}</div>
      <div className="bubble">
        <ReactMarkdown>{message.content}</ReactMarkdown>
        {message.intent && (
          <span className="intent-tag">{message.intent}</span>
        )}
      </div>
    </div>
  );
}
