/**
 * API 服务层 — 与后端对话接口通信 (SSE 流式)
 */

import type { ChatRequest, ChatResponse } from "../types/chat";

const BASE_URL = "/api/v1";

/** SSE 事件回调 */
export interface StreamCallbacks {
  onToken: (token: string) => void;
  onIntent?: (data: { intent: string; sub_intent: string; confidence: number; entities: Record<string, unknown> }) => void;
  onSentiment?: (data: { score: number; emotion: string }) => void;
  onHandoff?: (data: { reason: string; priority?: string }) => void;
  onDone: (data: {
    reply: string;
    conversation_id: string;
    intent?: string;
    sub_intent?: string;
    sentiment_score?: number;
    knowledge_used?: boolean;
    tool_calls?: unknown;
    should_handoff?: boolean;
    handoff_reason?: string;
    elapsed_ms?: number;
  }) => void;
  onError: (error: string) => void;
}

/**
 * 发送消息（SSE 流式接收）
 * 解析标准 SSE 格式：event: <type>\ndata: <payload>\n\n
 */
export async function sendMessageStream(
  request: ChatRequest,
  callbacks: StreamCallbacks,
  externalSignal?: AbortSignal,
): Promise<AbortController> {
  const controller = new AbortController();
  const effectiveSignal = externalSignal || controller.signal;
  let doneDispatched = false;

  try {
    const response = await fetch(`${BASE_URL}/chat/send`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-Tenant-ID": "default",
      },
      body: JSON.stringify({
        message: request.message,
        conversation_id: request.conversation_id ?? null,
        channel: request.channel ?? "web",
      }),
      signal: effectiveSignal,
    });

    if (!response.ok) {
      callbacks.onError(`请求失败: ${response.status} ${response.statusText}`);
      return controller;
    }

    const reader = response.body?.getReader();
    if (!reader) {
      callbacks.onError("无法读取响应流");
      return controller;
    }

    const decoder = new TextDecoder();
    let buffer = "";
    let currentEventType = "";

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });

      // SSE 事件以 \n\n 分隔
      const parts = buffer.split("\n\n");
      buffer = parts.pop() || "";

      for (const part of parts) {
        if (!part.trim()) continue;

        const lines = part.split("\n");
        let eventType = "";
        let dataStr = "";

        for (const line of lines) {
          if (line.startsWith("event: ")) {
            eventType = line.slice(7).trim();
          } else if (line.startsWith("data: ")) {
            dataStr = line.slice(6).trim();
          }
        }

        if (!dataStr) continue;

        // 如果当前事件没有 event: 行，保持上一个事件类型
        if (eventType) {
          currentEventType = eventType;
        }

        // 尝试 JSON 解析
        let parsed: unknown;
        try {
          parsed = JSON.parse(dataStr);
        } catch {
          parsed = dataStr;
        }

        // 根据事件类型分发
        if (dispatchEvent(currentEventType || "message", parsed, callbacks)) {
          doneDispatched = true;
        }
      }
    }

    // 处理 stream 末尾可能残留的数据
    if (buffer.trim()) {
      const lines = buffer.split("\n");
      let eventType = "";
      let dataStr = "";
      for (const line of lines) {
        if (line.startsWith("event: ")) {
          eventType = line.slice(7).trim();
        } else if (line.startsWith("data: ")) {
          dataStr = line.slice(6).trim();
        }
      }
      if (dataStr) {
        let parsed: unknown;
        try {
          parsed = JSON.parse(dataStr);
        } catch {
          parsed = dataStr;
        }
        if (dispatchEvent(eventType || currentEventType || "done", parsed, callbacks)) {
          doneDispatched = true;
        }
      }
    }

    // 确保 onDone 至少被调用一次（仅当尚未触发过）
    if (!doneDispatched) {
      callbacks.onDone({ conversation_id: "", reply: "" });
    }
  } catch (err: unknown) {
    if (err instanceof DOMException && err.name === "AbortError") return controller;
    const message = err instanceof Error ? err.message : String(err);
    callbacks.onError(`网络错误: ${message}`);
  }
  return controller;
}

/** 根据事件类型分发到对应回调，返回 true 表示分发了 done 事件 */
function dispatchEvent(
  type: string,
  data: unknown,
  callbacks: StreamCallbacks,
): boolean {
  switch (type) {
    case "token":
      callbacks.onToken(typeof data === "string" ? data : String(data));
      return false;
    case "intent":
      if (callbacks.onIntent && typeof data === "object" && data !== null) {
        callbacks.onIntent(data as Parameters<NonNullable<StreamCallbacks["onIntent"]>>[0]);
      }
      return false;
    case "sentiment":
      if (callbacks.onSentiment && typeof data === "object" && data !== null) {
        callbacks.onSentiment(data as Parameters<NonNullable<StreamCallbacks["onSentiment"]>>[0]);
      }
      return false;
    case "handoff":
      if (callbacks.onHandoff && typeof data === "object" && data !== null) {
        callbacks.onHandoff(data as Parameters<NonNullable<StreamCallbacks["onHandoff"]>>[0]);
      }
      return false;
    case "done":
      if (typeof data === "object" && data !== null) {
        callbacks.onDone(data as Parameters<StreamCallbacks["onDone"]>[0]);
        return true;
      }
      return false;
    case "error":
      if (typeof data === "object" && data !== null && "error" in (data as Record<string, unknown>)) {
        callbacks.onError((data as { error: string }).error);
        return true;  // 当作终结事件，阻止 fallback onDone
      }
      return false;
    default:
      // 未知事件类型，尝试当 token 处理
      if (typeof data === "string") {
        callbacks.onToken(data);
      }
      return false;
  }
}

/**
 * 获取会话历史消息
 */
export async function getHistory(conversationId: string): Promise<{
  conversation_id: string;
  messages: Array<{
    id: string;
    role: string;
    content: string;
  }>;
}> {
  const response = await fetch(`${BASE_URL}/chat/history/${conversationId}`, {
    headers: { "X-Tenant-ID": "default" },
  });
  return response.json();
}
