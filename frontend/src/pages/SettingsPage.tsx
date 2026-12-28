import { useCallback, useState, useEffect } from 'react';
import { Shield, Key, Bell, Database, Globe, Activity, RefreshCw } from 'lucide-react';
import api from '../services/api';
import type { Agent } from '../types';
import { useAppStore } from '../store';
import { PageHeading } from '../editorial/Workspace';


export default function SettingsPage() {
  const agents = useAppStore((s) => s.agents);
  const [health, setHealth] = useState<Record<string, unknown>>({});
  const [metrics, setMetrics] = useState<Record<string, unknown>>({});
  const [loading, setLoading] = useState(true);

  const fetchStatus = useCallback(() => {
    return Promise.all([
      api.get('/api/health').catch(() => ({ data: {} })),
      api.get('/api/observability/metrics').catch(() => ({ data: { data: {} } })),
    ]).then(([hRes, mRes]) => {
      setHealth(hRes.data || {});
      setMetrics(mRes.data?.data || mRes.data || {});
    }).finally(() => setLoading(false));
  }, []);

  useEffect(() => { void fetchStatus(); }, [fetchStatus]);

  const guardrailStats = useGuardrailStats();

  const llmStatus: 'active' | 'inactive' = health.llm_configured ? 'active' : 'inactive';

  const sections = [
    {
      id: 'platform',
      title: '平台集成配置',
      icon: Globe,
      items: [
        { label: '小红书开放平台', status: agents.some((a: Agent) => a.name?.includes('content')) ? ('connected' as const) : ('disconnected' as const), desc: '内容创作 Agent 已关联' },
        { label: '微信公众号', status: agents.some((a: Agent) => a.name?.includes('product')) ? ('connected' as const) : ('disconnected' as const), desc: '竞品分析 Agent 已关联' },
        { label: '抖音开放平台', status: agents.some((a: Agent) => a.name?.includes('ad')) ? ('connected' as const) : ('disconnected' as const), desc: '内容优化 Agent 已关联' },
      ],
    },
    {
      id: 'ai',
      title: 'AI 模型配置',
      icon: Activity,
      items: [
        { label: 'LLM 状态', status: llmStatus, desc: `主模型 ${health.llm_configured ? '已配置' : 'API Key 未设置'}` },
        { label: '向量模型', status: 'active' as const, desc: 'text2vec-base-chinese (768维)' },
      ],
    },
    {
      id: 'observability',
      title: '运行状态',
      icon: Activity,
      items: [
        { label: '服务运行时间', status: 'active' as const, desc: `${Math.floor(Number(metrics.uptime_seconds || 0) / 3600)}h ${Math.floor((Number(metrics.uptime_seconds || 0) % 3600) / 60)}m` },
        { label: '总请求数', status: 'active' as const, desc: `${metrics.total_requests || 0} 次请求` },
        { label: 'P95 延迟', status: Number(metrics.p95_latency_ms || 0) < 500 ? 'active' as const : 'inactive' as const, desc: `${Number(metrics.p95_latency_ms || 0).toFixed(0)}ms` },
      ],
    },
    {
      id: 'security',
      title: '安全与护栏',
      icon: Shield,
      items: [
        { label: '内容安全检测', status: 'active' as const, desc: `已检测 ${guardrailStats.total_checks || 0} 次 · 拦截率 ${((guardrailStats.pass_rate || 1) * 100).toFixed(0)}%` },
        { label: '高风险操作审批', status: 'active' as const, desc: '敏感内容发布/数据导出等操作需人工确认' },
        { label: '操作审计日志', status: 'active' as const, desc: '所有 AI 操作已记录' },
      ],
    },
    {
      id: 'notification',
      title: '通知偏好',
      icon: Bell,
      items: [
        { label: '库存预警通知', status: 'active' as const, desc: '站内信/WS 实时推送' },
        { label: '负面评论告警', status: 'active' as const, desc: 'WebSocket 实时推送' },
        { label: '日报推送', status: 'active' as const, desc: 'Degraded · 尚未配置 SMTP' },
      ],
    },
    {
      id: 'data',
      title: '数据与隐私',
      icon: Database,
      items: [
        { label: '数据存储', status: 'active' as const, desc: 'SQLite WAL · 本地文件' },
        { label: '向量数据库', status: 'active' as const, desc: 'sqlite-vec · 本地运行' },
      ],
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeading
        title="设置"
        description="管理平台集成、AI 模型、安全护栏与通知偏好"
        action={<button onClick={() => { setLoading(true); void fetchStatus(); }} className="flex items-center gap-1.5 text-xs text-slate-400 hover:text-slate-700 transition-colors">
          <RefreshCw size={12} className={loading ? 'animate-spin' : ''} /> 刷新
        </button>}
      />

      <div className="space-y-4">
        {sections.map((section) => {
          const Icon = section.icon;
          return (
            <div key={section.id} className="bg-white backdrop-blur rounded-xl border border-slate-200 overflow-hidden">
              <div className="p-5 border-b border-slate-200 bg-gradient-to-r from-medical-500/5 to-transparent">
                <div className="flex items-center gap-3">
                  <div className="p-2 rounded-lg bg-medical-50"><Icon size={18} className="text-medical-600" /></div>
                  <h3 className="text-sm font-semibold text-slate-900">{section.title}</h3>
                </div>
              </div>
              <div className="divide-y divide-slate-100">
                {section.items.map((item) => (
                  <div key={item.label} className="px-5 py-3 flex items-center justify-between">
                    <div>
                      <p className="text-sm text-slate-800">{item.label}</p>
                      <p className="text-xs text-slate-400 mt-0.5">{item.desc}</p>
                    </div>
                    <span className={`text-xs px-2.5 py-1 rounded-full flex items-center gap-1.5 ${
                      item.status === 'connected' || item.status === 'active' ? 'bg-health-50 text-health-600' : 'bg-slate-100 text-slate-400'
                    }`}>
                      <span className={`w-1.5 h-1.5 rounded-full ${item.status === 'connected' || item.status === 'active' ? 'bg-health-500' : 'bg-slate-300'}`} />
                      {item.status === 'connected' && '已连接'}
                      {item.status === 'active' && '运行中'}
                      {item.status === 'disconnected' && '未连接'}
                      {item.status === 'inactive' && '未配置'}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          );
        })}
      </div>

      <div className="bg-white backdrop-blur rounded-xl border border-slate-200 p-5 bg-gradient-to-r from-warning-500/5 to-transparent">
        <div className="flex items-start gap-3">
          <div className="p-2 rounded-lg bg-warning-50"><Key size={18} className="text-warning-600" /></div>
          <div>
            <h3 className="text-sm font-semibold text-slate-900">API 密钥管理</h3>
            <p className="text-xs text-slate-500 mt-1">LLM API Key 配置在 .env 文件中。如需更换密钥，请修改 DASHSCOPE_API_KEY 环境变量。</p>
          </div>
        </div>
      </div>
    </div>
  );
}

function useGuardrailStats(): { total_checks: number; pass_rate: number } {
  const [stats, setStats] = useState({ total_checks: 0, pass_rate: 1 });
  useEffect(() => {
    api.get('/api/guardrails/stats').then((r) => {
      const d = r.data?.data || r.data || {};
      setStats({ total_checks: d.total_checks || 0, pass_rate: d.pass_rate ?? 1 });
    }).catch(() => {});
  }, []);
  return stats;
}
