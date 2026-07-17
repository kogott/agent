/** 消息角色 */
export type MessageRole = "user" | "assistant" | "system" | "tool";

/** 单条消息 */
export interface Message {
  id: string;
  role: MessageRole;
  content: string;
  intent?: string;
  sentimentScore?: number;
  timestamp: Date;
}

/** 发送消息请求 */
export interface ChatRequest {
  message: string;
  conversation_id?: string | null;
  channel?: string;
}

/** 对话响应 */
export interface ChatResponse {
  conversation_id: string;
  reply: string;
  intent?: string | null;
  sentiment_score?: number | null;
  tool_calls?: Array<{
    name: string;
    input: Record<string, unknown>;
    output: Record<string, unknown> | null;
  }> | null;
}

/** 连接状态 */
export type ConnectionStatus = "connecting" | "connected" | "disconnected" | "error";
