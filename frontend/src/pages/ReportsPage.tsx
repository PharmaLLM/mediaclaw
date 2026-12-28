import { useState, useEffect } from 'react';
import { FileText, TrendingUp, Activity, Loader2 } from 'lucide-react';
import api from '../services/api';
import { PageHeading } from '../editorial/Workspace';

type ReportTrace = { trace_id: string; agent_name: string; user_input: string; latency_ms?: number; error?: string };

export default function ReportsPage() {
  const [metrics, setMetrics] = useState<Record<string, unknown>>({});
  const [traces, setTraces] = useState<ReportTrace[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([
      api.get('/api/observability/metrics').then(r => r.data?.data || r.data || {}).catch(() => ({})),
      api.get('/api/observability/traces?limit=10').then(r => r.data?.data || []).catch(() => []),
    ]).then(([m, t]) => {
      setMetrics(m);
      setTraces(t);
      setLoading(false);
    });
  }, []);

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <Loader2 size={24} className="animate-spin text-medical-600" />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <PageHeading title="运行报告" description="AI Agent 执行追踪与系统指标" />

      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        {[
          { label: '总请求数', value: metrics.total_requests || 0, icon: Activity },
          { label: 'P95 延迟', value: `${Number(metrics.p95_latency_ms || 0).toFixed(0)}ms`, icon: TrendingUp },
          { label: '错误率', value: `${((Number(metrics.error_rate) || 0) * 100).toFixed(1)}%`, icon: FileText },
          { label: 'Token 消耗', value: Number(metrics.total_llm_tokens || 0).toLocaleString(), icon: FileText },
        ].map((item) => {
          const Icon = item.icon;
          return (
            <div key={item.label} className="bg-white backdrop-blur rounded-xl border border-slate-200 p-4">
              <div className="flex items-center gap-2 mb-2">
                <Icon size={16} className="text-medical-600" />
                <span className="text-xs text-slate-400">{item.label}</span>
              </div>
              <p className="text-xl font-semibold text-slate-900">{String(item.value)}</p>
            </div>
          );
        })}
      </div>

      <div className="bg-white backdrop-blur rounded-xl border border-slate-200 p-4">
        <h3 className="text-sm font-semibold text-slate-800 mb-3">最近追踪</h3>
        {traces.length === 0 ? (
          <p className="text-sm text-slate-400 py-8 text-center">暂无追踪数据</p>
        ) : (
          <div className="space-y-2">
            {traces.map(t => (
              <div key={t.trace_id} className="flex items-center gap-3 text-xs p-2 rounded-lg hover:bg-slate-50">
                <span className="text-slate-400 font-mono w-16 truncate">{t.trace_id?.slice(-8)}</span>
                <span className="text-slate-500 w-20">{t.agent_name}</span>
                <span className="text-slate-400 flex-1 truncate">{t.user_input}</span>
                <span className="text-slate-400 w-16 text-right">{t.latency_ms?.toFixed(0)}ms</span>
                {t.error ? (
                  <span className="text-alert-600 w-12 text-right">错误</span>
                ) : (
                  <span className="text-health-600 w-12 text-right">成功</span>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}