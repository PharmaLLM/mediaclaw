import { isAxiosError } from 'axios';
import type { CollaborationSession } from '../types';
import { useState, useEffect, useCallback } from 'react';
import { Workflow, Play, CheckCircle, AlertCircle, Clock, XCircle, Loader2, ChevronDown, ChevronRight, FileText, Users, Brain, Sparkles, Send } from 'lucide-react';
import api from '../services/api';
import { PageHeading } from '../editorial/Workspace';

interface WorkflowStep {
  id: string;
  name: string;
  agent: string;
  action: string;
  status: string;
  result: Record<string, unknown>;
  error: string;
}

interface WorkflowExecution {
  id: string;
  name: string;
  description: string;
  trigger: string;
  status: string;
  steps: WorkflowStep[];
  created_at: number;
  started_at: number;
  completed_at: number;
  error: string;
}

const statusIcon: Record<string, typeof Clock> = {
  running: Loader2, completed: CheckCircle, failed: XCircle,
  pending: Clock, waiting_approval: AlertCircle, cancelled: XCircle,
};

const stepStatusIcon: Record<string, typeof CheckCircle> = {
  running: Loader2, completed: CheckCircle, failed: AlertCircle,
  pending: Clock, skipped: XCircle,
};

const statusColor: Record<string, string> = {
  running: 'text-medical-600', completed: 'text-health-600', failed: 'text-alert-600',
  pending: 'text-slate-400', waiting_approval: 'text-warning-600', cancelled: 'text-slate-400', skipped: 'text-slate-400',
};

export default function ExecutionPage() {
  const [clock, setClock] = useState(() => Date.now() / 1000);
  const [executions, setExecutions] = useState<WorkflowExecution[]>([]);
  const [expandedId, setExpandedId] = useState<string | null>(null);
  const [workflows, setWorkflows] = useState<{ id: string; name: string; description: string }[]>([]);
  const [running, setRunning] = useState(false);
  const [activeTab, setActiveTab] = useState<'workflows' | 'collaboration'>('workflows');

  useEffect(() => {
    api.get('/api/workflows/definitions').then((r) => r.data?.data || r.data).then(setWorkflows).catch(() => []);
    api.get('/api/workflows/executions').then((r) => r.data?.data || r.data).then(setExecutions).catch(() => []);
  }, []);

  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key === 'k') {
        e.preventDefault();
        setActiveTab((prev) => prev === 'workflows' ? 'collaboration' : 'workflows');
      }
    };
    window.addEventListener('keydown', handler);
    return () => window.removeEventListener('keydown', handler);
  }, []);

  const runWorkflow = async (id: string) => {
    setRunning(true);
    try {
      await api.post(`/api/workflows/automation/${id}/execute`);
      const res = await api.get('/api/workflows/executions');
      setExecutions(res.data?.data || res.data);
    } catch {
      // ignore
    } finally {
      setRunning(false);
    }
  };

  const formatTime = (ts: number) => {
    if (!ts) return '-';
    return new Date(ts * 1000).toLocaleString('zh-CN', { month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' });
  };

  const hasRunningExecution = executions.some(execution => execution.started_at && !execution.completed_at);
  useEffect(() => {
    if (!hasRunningExecution) return;
    const timer = window.setInterval(() => setClock(Date.now() / 1000), 1000);
    return () => window.clearInterval(timer);
  }, [hasRunningExecution]);

  const duration = (e: WorkflowExecution) => {
    if (!e.started_at) return '-';
    const end = e.completed_at || clock;
    const sec = Math.max(0, Math.round(end - e.started_at));
    if (sec < 60) return `${sec}s`;
    return `${Math.floor(sec / 60)}m ${sec % 60}s`;
  };

  return (
    <div className="workspace-fill">
      <div className="mb-4 page-toolbar">
        <PageHeading title="自动化执行" description="查看工作流运行状态与多 Agent 协作结果" />
        <div className="flex items-center gap-1 bg-slate-50 border border-slate-200 rounded-lg p-0.5">
          <button
            onClick={() => setActiveTab('workflows')}
            className={`px-3 py-1.5 rounded-md text-xs font-medium transition-colors ${activeTab === 'workflows' ? 'bg-medical-600 text-white shadow-sm' : 'text-slate-500 hover:text-slate-700'}`}
          >
            <Workflow size={14} className="inline mr-1" />工作流
          </button>
          <button
            onClick={() => setActiveTab('collaboration')}
            className={`px-3 py-1.5 rounded-md text-xs font-medium transition-colors ${activeTab === 'collaboration' ? 'bg-medical-600 text-white shadow-sm' : 'text-slate-500 hover:text-slate-700'}`}
          >
            <Brain size={14} className="inline mr-1" />协作结果
          </button>
        </div>
      </div>

      {activeTab === 'workflows' ? (
        <div className="flex flex-col flex-1 min-h-0">
          <div className="mb-4">
            <h3 className="text-xs font-medium text-slate-400 uppercase tracking-wider mb-2">可执行工作流</h3>
            <div className="grid grid-cols-1 gap-2">
              {workflows.map((w) => (
                <div key={w.id} className="flex items-center gap-3 px-4 py-3 bg-white rounded-lg border border-slate-200 shadow-sm">
                  <div className="p-1.5 bg-medical-50 rounded-lg">
                    <Workflow size={16} className="text-medical-600" />
                  </div>
                  <div className="flex-1 min-w-0">
                    <p className="text-sm font-medium text-slate-800">{w.name}</p>
                    <p className="text-xs text-slate-400 truncate">{w.description}</p>
                  </div>
                  <button
                    onClick={() => runWorkflow(w.id)}
                    disabled={running}
                    className="flex items-center gap-2 px-3 py-1.5 bg-medical-600 text-white text-xs font-medium rounded-lg hover:bg-medical-500 transition-colors disabled:opacity-50 disabled:cursor-not-allowed shadow-sm"
                  >
                    {running ? <Loader2 size={14} className="animate-spin" /> : <Play size={14} />}
                    执行
                  </button>
                </div>
              ))}
            </div>
          </div>

          <div className="flex-1 min-h-0 overflow-auto pr-2">
            <h3 className="text-xs font-medium text-slate-400 uppercase tracking-wider mb-2">执行历史</h3>
            {executions.length === 0 ? (
              <div className="flex flex-col items-center justify-center py-12 text-slate-400">
                <FileText size={32} className="mb-3 opacity-40" />
                <p className="text-sm">暂无执行记录</p>
              </div>
            ) : (
              <div className="space-y-2">
                {executions.map((e) => {
                  const isExpanded = expandedId === e.id;
                  const StatusIcon = statusIcon[e.status] || Clock;
                  return (
                    <div key={e.id} className="bg-white rounded-lg border border-slate-200 overflow-hidden shadow-sm">
                      <button
                        onClick={() => setExpandedId(isExpanded ? null : e.id)}
                        className="w-full flex items-center gap-3 px-4 py-3 text-left hover:bg-slate-50 transition-colors"
                      >
                        <StatusIcon size={16} className={`${statusColor[e.status]} flex-shrink-0 ${e.status === 'running' ? 'animate-spin' : ''}`} />
                        <div className="flex-1 min-w-0">
                          <p className="text-sm font-medium text-slate-800 truncate">{e.name}</p>
                          <p className="text-xs text-slate-400">{formatTime(e.created_at)} · {duration(e)}</p>
                        </div>
                        <span className={`text-xs font-medium px-2 py-0.5 rounded-full ${
                          e.status === 'completed' ? 'bg-health-50 text-health-600' :
                          e.status === 'failed' ? 'bg-alert-50 text-alert-600' :
                          e.status === 'running' ? 'bg-medical-50 text-medical-600' :
                          'bg-slate-100 text-slate-500'
                        }`}>
                          {e.status === 'running' ? '运行中' : e.status === 'completed' ? '已完成' : e.status === 'failed' ? '失败' : e.status}
                        </span>
                        {isExpanded ? <ChevronDown size={16} className="text-slate-400" /> : <ChevronRight size={16} className="text-slate-400" />}
                      </button>
                      {isExpanded && (
                        <div className="px-4 pb-3 border-t border-slate-200 pt-3 space-y-2">
                          <p className="text-xs text-slate-500">{e.description}</p>
                          {e.error && (
                            <div className="flex items-center gap-2 bg-alert-50 rounded-lg px-3 py-2 text-xs text-alert-600">
                              <AlertCircle size={14} /><span>{e.error}</span>
                            </div>
                          )}
                          <div className="space-y-1.5">
                            <p className="text-[10px] font-medium text-slate-400 uppercase tracking-wider">步骤</p>
                            {e.steps.map((s, i) => {
                              const StepIcon = stepStatusIcon[s.status] || Clock;
                              return (
                                <div key={s.id} className="flex items-center gap-2 text-xs">
                                  <span className="text-slate-400 font-mono w-4">{i + 1}</span>
                                  <StepIcon size={14} className={`${statusColor[s.status]} flex-shrink-0 ${s.status === 'running' ? 'animate-spin' : ''}`} />
                                  <span className={`flex-1 ${s.status === 'skipped' ? 'text-slate-400 line-through' : 'text-slate-700'}`}>{s.name}</span>
                                  <span className="text-slate-400 text-[10px]">{s.agent}</span>
                                </div>
                              );
                            })}
                          </div>
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        </div>
      ) : (
        <CollaborationTab />
      )}
    </div>
  );
}


function CollaborationTab() {
  const [input, setInput] = useState('');
  const [results, setResults] = useState<Array<{ id: string; input: string; summary: string; subtask_results: CollaborationSession['subtask_results']; duration_ms: number; timestamp: number }>>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const submitCollaboration = useCallback(async () => {
    if (!input.trim() || loading) return;
    setLoading(true);
    setError('');

    const query = input.trim();
    setInput('');

    try {
      const res = await api.post('/api/collaboration/execute', { user_input: query });
      const data = res.data?.data || res.data;
      setResults((prev) => [{
        id: data.session_id || Date.now().toString(),
        input: query,
        summary: data.summary || '',
        subtask_results: data.subtask_results || [],
        duration_ms: data.duration_ms || 0,
        timestamp: Date.now(),
      }, ...prev]);
    } catch (e) {
      setError((isAxiosError<{ error?: string }>(e) && e.response?.data?.error) || '协作请求失败');
    } finally {
      setLoading(false);
    }
  }, [input, loading]);

  return (
    <div className="flex flex-col flex-1 min-h-0">
      <div className="mb-4 flex gap-2">
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && submitCollaboration()}
          placeholder="输入复杂任务让多个 Agent 协作完成，例如：帮我全面分析近期患者互动数据并给出运营改进建议"
          className="flex-1 px-4 py-2.5 bg-white border border-slate-200 rounded-xl text-sm text-slate-800 placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-medical-500/30"
        />
        <button
          onClick={submitCollaboration}
          disabled={loading || !input.trim()}
          className="px-4 py-2.5 bg-medical-600 hover:bg-medical-500 text-white rounded-xl text-sm font-medium flex items-center gap-2 transition-colors disabled:opacity-50 disabled:cursor-not-allowed shadow-sm"
        >
          {loading ? <Loader2 size={16} className="animate-spin" /> : <Send size={16} />}
          执行
        </button>
      </div>

      {error && (
        <div className="mb-3 flex items-center gap-2 bg-alert-50 rounded-lg px-3 py-2 text-xs text-alert-600">
          <AlertCircle size={14} /><span>{error}</span>
        </div>
      )}

      <div className="flex-1 min-h-0 overflow-auto pr-2 space-y-3">
        {results.length === 0 && !loading ? (
          <div className="flex flex-col items-center justify-center py-16 text-slate-400">
            <Users size={40} className="mb-4 opacity-30" />
            <p className="text-sm font-medium">多 Agent 协作</p>
            <p className="text-xs mt-1">输入复杂任务，Supervisor Agent 会将其分解并委派给多个专业 Agent 并行执行</p>
            <div className="mt-4 flex flex-wrap gap-2 justify-center">
              {['分析负面反馈并优化内容策略', '检查药品库存并生成补货建议', '分析竞品动态并生成运营优化建议'].map((hint) => (
                <button
                  key={hint}
                  onClick={() => setInput(hint)}
                  className="px-3 py-1.5 text-[10px] bg-slate-100 rounded-lg text-slate-500 hover:text-slate-800 hover:bg-slate-200 transition-colors"
                >
                  {hint}
                </button>
              ))}
            </div>
          </div>
        ) : (
          results.map((r) => (
            <div key={r.id} className="bg-white rounded-lg border border-slate-200 p-4 shadow-sm">
              <div className="flex items-center gap-2 mb-2">
                <Sparkles size={14} className="text-medical-600" />
                <span className="text-xs text-slate-400 font-medium truncate">"{r.input}"</span>
                <span className="text-[10px] text-slate-400 ml-auto">{r.duration_ms.toFixed(0)}ms</span>
              </div>

              <p className="text-sm text-slate-800 whitespace-pre-wrap mb-3">{r.summary}</p>

              {r.subtask_results.length > 0 && (
                <div className="space-y-1.5 border-t border-slate-200 pt-3">
                  <p className="text-[10px] font-medium text-slate-400 uppercase tracking-wider">子任务</p>
                  {r.subtask_results.map((st, i: number) => {
                    const StIcon = st.status === 'completed' ? CheckCircle : AlertCircle;
                    return (
                      <div key={st.id || i} className="flex items-start gap-2 text-xs">
                        <StIcon size={12} className={`mt-0.5 flex-shrink-0 ${st.status === 'completed' ? 'text-health-600' : 'text-alert-600'}`} />
                        <div className="flex-1 min-w-0">
                          <span className="text-slate-700">{st.agent}: </span>
                          <span className="text-slate-500">{st.description}</span>
                          {st.error && <span className="text-alert-600 ml-1">{st.error}</span>}
                          {Boolean(st.result?.summary) && (
                            <p className="text-slate-400 text-[11px] mt-0.5 truncate">{String(st.result?.summary).slice(0, 120)}</p>
                          )}
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          ))
        )}
      </div>
    </div>
  );
}
