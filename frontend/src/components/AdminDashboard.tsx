import { useState, useEffect } from "react";

interface DashboardData {
  metrics: {
    total_conversations: number;
    ai_resolved_rate: number;
    handoff_rate: number;
    avg_response_time_ms: number;
    avg_sentiment_score: number;
    satisfaction_rate: number;
  };
  sentiment_distribution: Record<string, number>;
  intent_distribution: Record<string, number>;
  top_questions: Array<{ question: string; count: number }>;
  system_health: Record<string, string>;
}

export default function AdminDashboard() {
  const [data, setData] = useState<DashboardData | null>(null);

  useEffect(() => {
    fetch("/api/v1/admin/dashboard", {
      headers: { "X-Tenant-ID": "default" },
    })
      .then((r) => r.json())
      .then(setData)
      .catch(console.error);
  }, []);

  if (!data) return <div className="loading">加载中...</div>;

  const { metrics } = data;

  return (
    <div className="admin-dashboard">
      <h2>📊 运营数据看板</h2>

      {/* 核心指标 */}
      <div className="metrics-grid">
        <MetricCard label="今日会话" value={metrics.total_conversations} unit="" />
        <MetricCard label="AI首轮解决率" value={Math.round(metrics.ai_resolved_rate * 100)} unit="%" color="#22c55e" />
        <MetricCard label="转人工率" value={Math.round(metrics.handoff_rate * 100)} unit="%" color="#f59e0b" />
        <MetricCard label="平均响应时间" value={Math.round(metrics.avg_response_time_ms / 100) / 10} unit="s" color="#3b82f6" />
        <MetricCard label="满意度" value={Math.round(metrics.satisfaction_rate * 100)} unit="%" color="#8b5cf6" />
        <MetricCard label="情感评分" value={metrics.avg_sentiment_score} unit="/5" color="#ec4899" />
      </div>

      {/* 意图分布 */}
      <div className="panel">
        <h3>🎯 意图分布</h3>
        <div className="bar-chart">
          {Object.entries(data.intent_distribution).map(([key, value]) => (
            <div key={key} className="bar-row">
              <span className="bar-label">{key}</span>
              <div className="bar-track">
                <div
                  className="bar-fill"
                  style={{ width: `${(value / Math.max(...Object.values(data.intent_distribution))) * 100}%` }}
                />
              </div>
              <span className="bar-value">{value}</span>
            </div>
          ))}
        </div>
      </div>

      {/* 系统健康 */}
      <div className="panel">
        <h3>🖥 系统健康状态</h3>
        <div className="health-grid">
          {Object.entries(data.system_health).map(([key, value]) => (
            <div key={key} className="health-item">
              <span className={`status-dot ${value === "healthy" ? "healthy" : "unhealthy"}`} />
              <span>{key}</span>
              <span className="status-text">{value === "healthy" ? "正常" : "异常"}</span>
            </div>
          ))}
        </div>
      </div>

      {/* 热门问题 */}
      <div className="panel">
        <h3>🔥 热门问题 TOP5</h3>
        <ol className="top-list">
          {data.top_questions.map((item, i) => (
            <li key={i}>
              <span>{item.question}</span>
              <span className="count">{item.count}次</span>
            </li>
          ))}
        </ol>
      </div>
    </div>
  );
}

function MetricCard({ label, value, unit, color }: { label: string; value: number; unit: string; color?: string }) {
  return (
    <div className="metric-card">
      <div className="metric-label">{label}</div>
      <div className="metric-value" style={{ color: color || "inherit" }}>
        {value}
        <span className="metric-unit">{unit}</span>
      </div>
    </div>
  );
}
