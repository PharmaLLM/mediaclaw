import { useState } from 'react';
import {
  Users, Sparkles, CheckCircle, XCircle, Clock, Loader2, ArrowRight,
  Bot,
} from 'lucide-react';
import { collaborationAPI } from '../services/api';
import { agentConfig } from '../constants/agents';
import { useAppStore } from '../store';
import MarkdownRenderer from '../components/MarkdownRenderer';
import type { CollaborationSession } from '../types';
import { PageHeading } from '../editorial/Workspace';

export default function CollaborationPage() {
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<CollaborationSession | null>(null);
  const [history, setHistory] = useState<CollaborationSession[]>([]);
  const addToast = useAppStore((s) => s.addToast);

  const handleExecute = async () => {
    if (!input.trim()) return;
    setLoading(true);
    try {
      const res = await collaborationAPI.execute(input);
      if (res.success) {
        const session: CollaborationSession = res.data;
        setResult(session);
        setHistory((prev) => [session, ...prev]);
      }
    } catch {
      addToast({ type: 'alert', title: '协作失败', message: '多Agent协作执行出错' });
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeading title="多 Agent 协作" description="Supervisor Agent 将复杂任务分解并委派给多个专业 Agent 并行执行" />

      <div className="bg-white backdrop-blur rounded-xl border border-slate-200 p-4">
        <div className="flex flex-wrap gap-3">
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="描述复杂任务，例如：分析竞品动态趋势并优化内容策略..."
            className="flex-1 min-w-[220px] px-4 py-3 bg-slate-100 border border-slate-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-medical-500/30 text-sm"
            onKeyDown={(e) => e.key === 'Enter' && handleExecute()}
          />
          <button
            onClick={handleExecute}
            disabled={!input.trim() || loading}
            className="px-6 py-3 bg-brand-500 text-white text-sm font-medium rounded-xl hover:bg-brand-600 disabled:opacity-50 disabled:cursor-not-allowed transition-colors flex items-center gap-2"
          >
            {loading ? (
              <>
                <Loader2 size={16} className="animate-spin" />
                执行中...
              </>
            ) : (
              <>
                <Sparkles size={16} />
                发起协作
              </>
            )}
          </button>
        </div>
      </div>

      {result && (
        <div
          className="animate-fadeIn bg-white backdrop-blur rounded-xl border border-slate-200 p-6"
        >
          <div className="flex items-center gap-3 mb-4">
            <div className="p-2 bg-medical-50 rounded-xl">
              <Users size={20} className="text-medical-600" />
            </div>
            <div>
              <h3 className="text-sm font-semibold text-slate-800">协作结果</h3>
              <p className="text-xs text-slate-400">耗时: {Math.round(result.duration_ms)}ms · 会话ID: {result.session_id}</p>
            </div>
          </div>

          <MarkdownRenderer content={result.summary} />

          {result.subtask_results && result.subtask_results.length > 0 && (
            <div className="space-y-3">
              <h4 className="text-xs font-semibold text-slate-500 uppercase tracking-wider">子任务执行详情</h4>
              {result.subtask_results.map((st) => {
                const Icon = agentConfig[st.agent]?.icon || Bot;
                return (
                  <div
                    key={st.id}
                    className="animate-fadeIn flex items-center gap-3 p-3 bg-slate-50 rounded-lg"
                  >
                    <div className="p-1.5 bg-slate-100 rounded text-slate-500">
                      <Icon size={16} />
                    </div>
                    <div className="flex-1 min-w-0">
                      <MarkdownRenderer content={st.description} />
                      <p className="text-xs text-slate-400">Agent: {st.agent}</p>
                    </div>
                    {st.status === 'completed' ? (
                      <CheckCircle size={18} className="text-health-600" />
                    ) : st.status === 'failed' ? (
                      <XCircle size={18} className="text-alert-600" />
                    ) : (
                      <Clock size={18} className="text-yellow-400" />
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}

      {history.length > 0 && (
        <div className="bg-white backdrop-blur rounded-xl border border-slate-200 p-4">
          <h3 className="text-sm font-semibold text-slate-800 mb-3">协作历史</h3>
          <div className="space-y-2">
            {history.map((h, idx) => (
              <div key={idx} className="flex items-center justify-between p-3 bg-slate-50 rounded-lg">
                <div className="flex-1 min-w-0">
                  <p className="text-xs text-slate-700 truncate">{h.summary}</p>
                  <p className="text-[10px] text-slate-400 mt-0.5">{h.subtask_results?.length || 0} 个子任务 · {Math.round(h.duration_ms)}ms</p>
                </div>
                <ArrowRight size={14} className="text-slate-400 ml-3" />
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
