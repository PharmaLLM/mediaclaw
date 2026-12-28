import { useState, useEffect, useMemo } from 'react';
import {
  Eye, BarChart3,
  Search, Loader2,
  Bot,
} from 'lucide-react';
import { observabilityAPI } from '../services/api';
import { agentConfig } from '../constants/agents';
import { useAppStore } from '../store';
import type { ObservabilityMetrics, AgentTrace, AgentStat } from '../types';
import { PageHeading } from '../editorial/Workspace';

export default function ObservabilityPage() {
  const [metrics, setMetrics] = useState<ObservabilityMetrics | null>(null);
  const [traces, setTraces] = useState<AgentTrace[]>([]);
  const [agentStats, setAgentStats] = useState<AgentStat[]>([]);
  const [refreshCount, setRefreshCount] = useState(0);
  const [loading, setLoading] = useState(true);
  const [filterAgent, setFilterAgent] = useState('');
  const [searchTrace, setSearchTrace] = useState('');
  const addToast = useAppStore(s => s.addToast);

  useEffect(() => {
    async function fetchData() {
      try {
        const [m, t, as] = await Promise.all([
          observabilityAPI.getMetrics().catch(() => null),
          observabilityAPI.getTraces(30).catch(() => ({ traces: [] })),
          observabilityAPI.getAgentStats().catch(() => ({ agents: [] })),
        ]);
        setMetrics(m);
        setTraces(t.traces || []);
        setAgentStats(as.agents || []);
      } catch {
        addToast({ type: 'alert', title: '加载失败', message: '可观测性数据加载失败' });
      } finally {
        setLoading(false);
      }
    }
    void fetchData();
    const interval = setInterval(fetchData, 60000);
    return () => clearInterval(interval);
  }, [addToast, refreshCount]);

  const filteredTraces = useMemo(() => traces.filter(t => {
    if (filterAgent && t.agent_name !== filterAgent) return false;
    if (searchTrace && !t.user_input.toLowerCase().includes(searchTrace.toLowerCase())) return false;
    return true;
  }), [traces, filterAgent, searchTrace]);

  const uniqueAgents = [...new Set(traces.map(t => t.agent_name))];

  const formatLatency = (ms: number) => {
    if (ms < 1000) return `${ms}ms`;
    return `${(ms / 1000).toFixed(1)}s`;
  };

  const formatDuration = (sec: number) => {
    const h = Math.floor(sec / 3600);
    const m = Math.floor((sec % 3600) / 60);
    if (h > 0) return `${h}h ${m}m`;
    return `${m}m`;
  };

  if (loading) {
    return (
      <div className="space-y-4">
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          {[...Array(4)].map((_, i) => (
            <div key={i} className="h-20 bg-white rounded-xl border border-slate-200 animate-pulse" />
          ))}
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <PageHeading
        title="系统可观测性"
        description="全链路监控 Agent 性能、延迟、错误率与 Token 消耗"
        action={<button onClick={() => setRefreshCount(count => count + 1)} className="p-2 bg-slate-100 rounded-lg hover:bg-slate-200 transition-colors">
          <Loader2 size={16} className="text-slate-500" />
        </button>}
      />

      {metrics && (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          <div className="bg-white backdrop-blur rounded-xl border border-slate-200 p-4">
            <p className="text-xs text-slate-500">总请求</p>
            <p className="text-lg font-semibold text-slate-900 mt-1">{(metrics.total_requests ?? 0).toLocaleString()}</p>
          </div>
          <div className="bg-white backdrop-blur rounded-xl border border-slate-200 p-4">
            <p className="text-xs text-slate-500">错误率</p>
            <p className={`text-lg font-semibold mt-1 ${(metrics.error_rate ?? 0) > 5 ? 'text-alert-600' : 'text-health-600'}`}>
              {(metrics.error_rate ?? 0).toFixed(2)}%
            </p>
          </div>
          <div className="bg-white backdrop-blur rounded-xl border border-slate-200 p-4">
            <p className="text-xs text-slate-500">平均延迟</p>
            <p className="text-lg font-semibold text-slate-900 mt-1">{formatLatency(metrics.avg_latency_ms ?? 0)}</p>
          </div>
          <div className="bg-white backdrop-blur rounded-xl border border-slate-200 p-4">
            <p className="text-xs text-slate-500">P95 延迟</p>
            <p className="text-lg font-semibold text-warning-600 mt-1">{formatLatency(metrics.p95_latency_ms ?? 0)}</p>
          </div>
          <div className="bg-white backdrop-blur rounded-xl border border-slate-200 p-4">
            <p className="text-xs text-slate-500">Token 消耗</p>
            <p className="text-lg font-semibold text-medical-600 mt-1">{((metrics.total_llm_tokens ?? 0) / 1000).toFixed(1)}K</p>
          </div>
          <div className="bg-white backdrop-blur rounded-xl border border-slate-200 p-4">
            <p className="text-xs text-slate-500">工具调用</p>
            <p className="text-lg font-semibold text-medical-600 mt-1">{metrics.total_tool_calls ?? 0}</p>
          </div>
          <div className="bg-white backdrop-blur rounded-xl border border-slate-200 p-4">
            <p className="text-xs text-slate-500">运行时长</p>
            <p className="text-lg font-semibold text-health-600 mt-1">{formatDuration(metrics.uptime_seconds ?? 0)}</p>
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="bg-white backdrop-blur rounded-xl border border-slate-200 p-4">
          <div className="flex items-center gap-2 mb-3">
            <BarChart3 size={16} className="text-medical-600" />
            <h3 className="text-sm font-semibold text-slate-800">Agent 性能排行</h3>
          </div>
          {agentStats.length === 0 ? (
            <p className="text-xs text-slate-400 text-center py-8">暂无数据</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-xs">
                <thead>
                  <tr className="border-b border-slate-200">
                    <th className="text-left py-2 px-3 text-slate-500 font-medium">Agent</th>
                    <th className="text-center py-2 px-3 text-slate-500 font-medium">调用</th>
                    <th className="text-center py-2 px-3 text-slate-500 font-medium">错误</th>
                    <th className="text-right py-2 px-3 text-slate-500 font-medium">平均延迟</th>
                  </tr>
                </thead>
                <tbody>
                  {agentStats.map((ag, i) => {
                    const Icon = agentConfig[ag.name]?.icon || Bot;
                    return (
                      <tr key={ag.name} className="border-b border-slate-200/50">
                        <td className="py-2 px-3">
                          <div className="flex items-center gap-2">
                            <span className="text-slate-400 w-4">{i + 1}</span>
                            <Icon size={14} className="text-slate-400" />
                            <span className="text-slate-700">{ag.name}</span>
                          </div>
                        </td>
                        <td className="text-center py-2 px-3 text-slate-700">{ag.count}</td>
                        <td className="text-center py-2 px-3">
                          <span className={ag.errors > 0 ? 'text-alert-600' : 'text-slate-400'}>{ag.errors}</span>
                        </td>
                        <td className="text-right py-2 px-3 text-slate-700">{formatLatency(ag.avg_latency_ms)}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>

        <div className="bg-white backdrop-blur rounded-xl border border-slate-200 p-4">
          <div className="flex items-center justify-between mb-3">
            <div className="flex items-center gap-2">
              <Eye size={16} className="text-medical-600" />
              <h3 className="text-sm font-semibold text-slate-800">请求追踪</h3>
            </div>
            <div className="flex items-center gap-2">
              {filterAgent && (
                <button
                  onClick={() => setFilterAgent('')}
                  className="flex items-center gap-1 px-2 py-1 bg-medical-50 text-medical-600 text-[10px] rounded"
                >
                  {filterAgent} ×
                </button>
              )}
            </div>
          </div>
          <div className="space-y-2 mb-3">
            <div className="relative">
              <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
              <input
                type="text"
                value={searchTrace}
                onChange={(e) => setSearchTrace(e.target.value)}
                placeholder="搜索用户输入..."
                aria-label="搜索用户输入"
                className="w-full pl-8 pr-3 py-2 text-xs bg-slate-100 border border-slate-200 rounded-lg focus:outline-none focus:ring-1 focus:ring-medical-500/30"
              />
            </div>
            <div className="flex flex-wrap gap-1">
              {uniqueAgents.slice(0, 5).map((agent) => (
                <button
                  key={agent}
                  onClick={() => setFilterAgent(filterAgent === agent ? '' : agent)}
                  className={`px-2 py-1 text-[10px] rounded-full transition-colors ${
                    filterAgent === agent
                      ? 'bg-brand-600 text-white'
                      : 'bg-slate-100 text-slate-500 hover:bg-slate-200'
                  }`}
                >
                  {agent}
                </button>
              ))}
            </div>
          </div>
          {filteredTraces.length === 0 ? (
            <p className="text-xs text-slate-400 text-center py-8">暂无追踪数据</p>
          ) : (
            <div className="space-y-2 max-h-80 overflow-y-auto">
              {filteredTraces.slice(0, 15).map((trace) => (
                <div
                  key={trace.trace_id}
                  className={`animate-fadeIn p-3 rounded-lg border text-xs ${
                    trace.error
                      ? 'border-red-500/30 bg-red-500/5'
                      : 'border-slate-200 hover:border-slate-200 bg-slate-50'
                  }`}
                >
                  <div className="flex items-center justify-between mb-1">
                    <div className="flex items-center gap-2">
                      <span className="text-slate-400 font-mono text-[10px]">{trace.trace_id.slice(0, 8)}</span>
                      <span className="text-slate-700">{trace.agent_name}</span>
                    </div>
                    <span className={trace.error ? 'text-alert-600' : 'text-health-600'}>
                      {formatLatency(trace.latency_ms)}
                    </span>
                  </div>
                  <p className="text-slate-500 truncate">{trace.user_input}</p>
                  {trace.error && (
                    <p className="text-alert-600 mt-1 font-mono text-[10px]">{trace.error}</p>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
