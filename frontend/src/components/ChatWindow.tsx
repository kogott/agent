import { useState, useRef, useEffect, useCallback } from "react";
import MessageBubble from "./MessageBubble";
import InputArea from "./InputArea";
import { sendMessageStream } from "../services/api";
import type { Message } from "../types/chat";

interface Props {
  messages: Message[];
  setMessages: (updater: Message[] | ((prev: Message[]) => Message[])) => void;
}

/** 从 localStorage 获取或生成新的 conversation_id */
function getConversationId(): string {
  const stored = localStorage.getItem("csbot_conv_id");
  if (stored) return stored;
  const newId = "conv_" + crypto.randomUUID().slice(0, 12);
  localStorage.setItem("csbot_conv_id", newId);
  return newId;
}

export default function ChatWindow({ messages, setMessages }: Props) {
  const [streaming, setStreaming] = useState("");
  const [loading, setLoading] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);
  const abortRef = useRef<AbortController | null>(null);

  // 自动滚动到底部
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, streaming]);

  // 组件卸载时取消进行中的请求
  useEffect(() => {
    return () => {
      abortRef.current?.abort();
    };
  }, []);

  const handleCancel = useCallback(() => {
    abortRef.current?.abort();
    setLoading(false);
    setStreaming("");
  }, []);

  const handleSend = async (text: string) => {
    // 如果有进行中的请求，先取消
    abortRef.current?.abort();

    // 创建新的 AbortController，在发送前就保存引用以便中途取消
    const newController = new AbortController();
    abortRef.current = newController;

    // 添加用户消息
    const userMsg: Message = {
      id: crypto.randomUUID(),
      role: "user",
      content: text,
      timestamp: new Date(),
    };
    setMessages((prev: Message[]) => [...prev, userMsg]);
    setLoading(true);
    setStreaming("");

    let streamedContent = "";
    let doneCalled = false;
    const conversationId = getConversationId();

    const controller = await sendMessageStream(
      {
        message: text,
        conversation_id: conversationId,
        channel: "web",
      },
      {
        onToken(token: string) {
          streamedContent += token;
          setStreaming(streamedContent);
        },
        onDone(data) {
          if (doneCalled) return;
          doneCalled = true;

          // 使用后端返回的 conversation_id 更新本地存储
          if (data.conversation_id) {
            localStorage.setItem("csbot_conv_id", data.conversation_id);
          }

          if (streamedContent) {
            const assistantMsg: Message = {
              id: crypto.randomUUID(),
              role: "assistant",
              content: streamedContent,
              intent: data.intent || undefined,
              sentimentScore: data.sentiment_score || undefined,
              timestamp: new Date(),
            };
            setMessages((prev: Message[]) => [...prev, assistantMsg]);
          }
          setStreaming("");
          setLoading(false);
          abortRef.current = null;
        },
        onError(error: string) {
          if (doneCalled) return;
          doneCalled = true;

          const errorMsg: Message = {
            id: crypto.randomUUID(),
            role: "assistant",
            content: `抱歉，出现了一些问题：${error}\n请稍后重试或联系人工客服。`,
            timestamp: new Date(),
          };
          setMessages((prev: Message[]) => [...prev, errorMsg]);
          setStreaming("");
          setLoading(false);
          abortRef.current = null;
        },
      },
      newController.signal,
    );

    // 如果 controller 与 newController 不同（外部 signal 下不创建内部 controller）
    // 保留着引用以便外部仍可取消
    abortRef.current = controller;
  };

  return (
    <div className="chat-window">
      <div className="messages-container">
        {messages.map((msg) => (
          <MessageBubble key={msg.id} message={msg} />
        ))}
        {streaming && (
          <div className="message assistant">
            <div className="bubble streaming">{streaming}</div>
          </div>
        )}
        {loading && !streaming && (
          <div className="message assistant">
            <div className="bubble thinking">正在思考...</div>
          </div>
        )}
        <div ref={bottomRef} />
      </div>
      <InputArea onSend={handleSend} disabled={loading} onCancel={loading ? handleCancel : undefined} />
    </div>
  );
}
