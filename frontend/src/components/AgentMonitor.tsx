import { useState, useEffect } from "react";

interface AgentState {
  agent_id: string;
  name: string;
  status: "idle" | "busy" | "offline";
  current_conversation: string | null;
}

interface QueueItem {
  conversation_id: string;
  user_id: string;
  priority: string;
  reason: string;
  sentiment_score: number;
  created_at: string;
}

export default function AgentMonitor() {
  const [agents, setAgents] = useState<AgentState[]>([]);
  const [metrics, setMetrics] = useState<any>(null);

  useEffect(() => {
    // 获取坐席列表
    fetch("/api/v1/handoff/agents", { headers: { "X-Tenant-ID": "default" } })
      .then((r) => r.json())
      .then((d) => setAgents(d.agents || d.data || []))
      .catch(console.error);

    // 获取实时指标
    fetch("/api/v1/admin/metrics", { headers: { "X-Tenant-ID": "default" } })
      .then((r) => r.json())
      .then(setMetrics)
      .catch(console.error);
  }, []);

  const idleCount = agents.filter((a) => a.status === "idle").length;
  const busyCount = agents.filter((a) => a.status === "busy").length;

  return (
    <div className="agent-monitor">
      <h2>🔄 人机协同监控</h2>

      {/* 实时指标 */}
      {metrics && (
        <div className="metrics-row">
          <div className="mini-metric">
            <span className="label">活跃会话</span>
            <span className="value">{metrics.active_conversations}</span>
          </div>
          <div className="mini-metric warning">
            <span className="label">排队等待</span>
            <span className="value">{metrics.waiting_in_queue}</span>
          </div>
          <div className="mini-metric">
            <span className="label">在线坐席</span>
            <span className="value">{metrics.online_agents}</span>
          </div>
          <div className="mini-metric">
            <span className="label">空闲/忙碌</span>
            <span className="value">{idleCount}/{busyCount}</span>
          </div>
          <div className="mini-metric">
            <span className="label">平均等待</span>
            <span className="value">{metrics.avg_queue_wait_seconds}s</span>
          </div>
        </div>
      )}

      {/* 坐席列表 */}
      <div className="panel">
        <h3>👥 坐席状态</h3>
        <div className="agent-list">
          {agents.map((agent) => (
            <div key={agent.agent_id} className={`agent-card ${agent.status}`}>
              <div className="agent-avatar">
                {agent.status === "idle" ? "🟢" : agent.status === "busy" ? "🔴" : "⚫"}
              </div>
              <div className="agent-info">
                <div className="agent-name">{agent.name}</div>
                <div className="agent-status-text">
                  {agent.status === "idle" ? "空闲" : agent.status === "busy" ? "服务中" : "离线"}
                </div>
                {agent.current_conversation && (
                  <div className="agent-conv">会话: {agent.current_conversation}</div>
                )}
              </div>
              {agent.status === "idle" && (
                <button className="action-btn">分配任务</button>
              )}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
