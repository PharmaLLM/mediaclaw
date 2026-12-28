import { useState, useEffect, useMemo } from 'react';
import { Plus, Sparkles, BrainCircuit, MessageSquare, AlertCircle } from 'lucide-react';
import { interactionsAPI } from '../services/api';
import { PLATFORMS } from '../constants/platforms';
import StatusBadge from '../components/StatusBadge';
import EmptyState from '../components/EmptyState';
import StatCard from '../components/StatCard';
import { PageHeading } from '../editorial/Workspace';
import type { PatientInteraction } from '../types';
import type { Interaction } from '../services/api';

type InteractionRecord = Interaction & Partial<Pick<PatientInteraction, 'patient_id' | 'patient_name' | 'intent'>>;
type InteractionsResponse = InteractionRecord[] | { interactions?: InteractionRecord[]; data?: InteractionRecord[] };
type PatientInteractionWithStatus = Pick<InteractionRecord, 'id' | 'platform' | 'content' | 'sentiment' | 'timestamp' | 'replied' | 'patient_id' | 'patient_name' | 'intent'> & { status: 'pending' | 'replied' };

export default function PatientPage() {
  const [interactions, setInteractions] = useState<PatientInteractionWithStatus[]>([]);
  const [stats, setStats] = useState({ total_pending: 0, sentiment_distribution: {} as Record<string, number>, pending_ratio: 0 });
  const [filter, setFilter] = useState<'all' | 'pending' | 'replied'>('pending');
  const [aiAnalyzing, setAiAnalyzing] = useState(false);
  const [aiAnalysisResults, setAiAnalysisResults] = useState<Record<string, { sentiment: string; ai_reply: string }>>({});
  const [showNewInteraction, setShowNewInteraction] = useState(false);
  const [newContent, setNewContent] = useState('');
  const [newPlatform, setNewPlatform] = useState('wechat');

  useEffect(() => {
    interactionsAPI.getAll().catch(() => []).then((response: InteractionsResponse) => {
      const raw = Array.isArray(response) ? response : response?.interactions || response?.data || [];
      const mapped = raw.map((interaction): PatientInteractionWithStatus => ({
        ...interaction,
        status: interaction.replied ? 'replied' : 'pending',
      }));
      setInteractions(mapped);
      const pending = mapped.filter((x: PatientInteractionWithStatus) => x.status === 'pending');
      const dist: Record<string, number> = {};
      mapped.forEach((x: PatientInteractionWithStatus) => { dist[x.sentiment] = (dist[x.sentiment] || 0) + 1; });
      setStats({ total_pending: pending.length, sentiment_distribution: dist, pending_ratio: mapped.length ? (pending.length / mapped.length) * 100 : 0 });
    });
  }, []);

  const handleAddInteraction = () => {
    if (!newContent.trim()) return;
    const newInteraction: PatientInteractionWithStatus = {
      id: Date.now().toString(),
      patient_id: 'manual',
      patient_name: '手动添加',
      content: newContent,
      platform: newPlatform,
      sentiment: 'neutral',
      intent: 'consultation',
      timestamp: new Date().toISOString(),
      replied: false,
      status: 'pending',
    };
    setInteractions(prev => [newInteraction, ...prev]);
    setNewContent('');
    setShowNewInteraction(false);
  };

  const handleAnalyzeInteraction = async (interactionId: string) => {
    const interaction = interactions.find(c => c.id === interactionId);
    if (!interaction) return;
    try {
      const analysis = await interactionsAPI.analyze({
        id: interactionId,
        platform: interaction.platform,
        content: interaction.content,
        language: 'auto',
      });
      setAiAnalysisResults(prev => ({ ...prev, [interactionId]: { sentiment: analysis.sentiment || '', ai_reply: analysis.suggested_reply || analysis.ai_reply || '' } }));
      setInteractions(prev => prev.map(c => c.id === interactionId ? { ...c, status: 'replied', replied: true } : c));
    } catch {
      setAiAnalysisResults(prev => ({ ...prev, [interactionId]: { sentiment: 'neutral', ai_reply: 'AI 回复生成失败' } }));
    }
  };

  const handleAnalyzeAll = async () => {
    setAiAnalyzing(true);
    const pendingInteractions = interactions.filter(c => c.status === 'pending').slice(0, 5);
    for (const interaction of pendingInteractions) {
      await handleAnalyzeInteraction(interaction.id);
    }
    setAiAnalyzing(false);
  };

  const filteredInteractions = useMemo(
    () => interactions
      .filter(c => filter === 'all' || c.status === filter),
    [interactions, filter]
  );

  const sentimentColors: Record<string, string> = {
    positive: 'text-health-600',
    negative: 'text-alert-600',
    neutral: 'text-warning-600',
  };

  const sentimentLabels: Record<string, string> = {
    positive: '😊 正面',
    negative: '😟 负面',
    neutral: '😐 中性',
  };

  return (
    <div className="space-y-4">
      <PageHeading title="患者互动" description="查看待处理咨询、情绪分布，并生成建议回复。" />
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <StatCard title="待处理互动" value={stats.total_pending} icon={MessageSquare} color="text-medical-600" bgColor="bg-medical-50" />
        <StatCard title="待处理占比" value={`${stats.pending_ratio.toFixed(1)}%`} icon={AlertCircle} color="text-warning-600" bgColor="bg-warning-50" />
        <StatCard title="正面情绪" value={stats.sentiment_distribution.positive ?? 0} icon={Sparkles} color="text-health-600" bgColor="bg-health-50" />
        <StatCard title="负面情绪" value={stats.sentiment_distribution.negative ?? 0} icon={AlertCircle} color="text-alert-600" bgColor="bg-alert-50" />
      </div>

      <div className="page-toolbar">
        <div className="flex items-center gap-2">
          <button onClick={() => setFilter('pending')} className={`px-3 py-1.5 text-xs font-medium rounded-lg transition-colors ${filter === 'pending' ? 'bg-brand-600 text-white' : 'bg-slate-100 text-slate-500 hover:bg-slate-200'}`}>
            待处理
          </button>
          <button onClick={() => setFilter('all')} className={`px-3 py-1.5 text-xs font-medium rounded-lg transition-colors ${filter === 'all' ? 'bg-brand-600 text-white' : 'bg-slate-100 text-slate-500 hover:bg-slate-200'}`}>
            全部
          </button>
          <button onClick={() => setFilter('replied')} className={`px-3 py-1.5 text-xs font-medium rounded-lg transition-colors ${filter === 'replied' ? 'bg-brand-600 text-white' : 'bg-slate-100 text-slate-500 hover:bg-slate-200'}`}>
            已回复
          </button>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={handleAnalyzeAll}
            disabled={aiAnalyzing}
            className="flex items-center gap-1.5 px-3 py-1.5 bg-medical-50 text-medical-600 text-xs font-medium rounded-lg hover:bg-medical-100 disabled:opacity-50 transition-colors"
          >
            {aiAnalyzing ? (
              <>
                <div className="w-3 h-3 border-2 border-purple-400/30 border-t-purple-400 rounded-full animate-spin" />
                分析中...
              </>
            ) : (
              <>
                <BrainCircuit size={14} />
                AI 批量分析
              </>
            )}
          </button>
          <button onClick={() => setShowNewInteraction(!showNewInteraction)} className="flex items-center gap-1 px-3 py-1.5 bg-health-50 text-health-600 text-xs font-medium rounded-lg hover:bg-health-500/20 transition-colors">
            <Plus size={14} /> 手动添加
          </button>
        </div>
      </div>

      {showNewInteraction && (
        <div className="flex gap-2 p-4 bg-slate-50 rounded-lg">
          <select value={newPlatform} onChange={(e) => setNewPlatform(e.target.value)} aria-label="选择平台" className="px-3 py-2 text-xs border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-medical-500/30 bg-transparent">
            {PLATFORMS.map(p => (
              <option key={p.id} value={p.id}>{p.label}</option>
            ))}
          </select>
          <input
            type="text"
            value={newContent}
            onChange={(e) => setNewContent(e.target.value)}
            placeholder="输入患者互动内容..."
            aria-label="输入患者互动内容"
            className="flex-1 px-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-medical-500/30"
            onKeyDown={(e) => e.key === 'Enter' && handleAddInteraction()}
          />
          <button onClick={handleAddInteraction} className="px-4 py-2 bg-brand-500 text-white text-sm font-medium rounded-lg hover:bg-brand-600 transition-colors">添加</button>
        </div>
      )}

      {filteredInteractions.length === 0 ? (
        <EmptyState title="暂无患者互动" description="等待自动采集或手动添加患者互动" actionLabel="手动添加互动" onAction={() => setShowNewInteraction(true)} />
      ) : (
        <div className="space-y-3">
          {filteredInteractions.map((interaction) => {
            const analysis = aiAnalysisResults[interaction.id];
            return (
              <div
                key={interaction.id}
                className={`p-4 border rounded-lg transition-all duration-500 ${analysis ? 'border-medical-300 bg-medical-50' : 'border-slate-200 hover:border-medical-500/30'}`}
              >
                <div className="flex items-start justify-between">
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2 mb-1">
                      <span className="text-sm font-medium text-slate-900">{interaction.patient_name || interaction.patient_id || '匿名患者'}</span>
                      <span className={`text-xs font-medium ${sentimentColors[interaction.sentiment] || 'text-slate-400'}`}>
                        {sentimentLabels[interaction.sentiment] || '😐 中性'}
                      </span>
                      <span className="text-xs text-slate-400">{interaction.platform}</span>
                    </div>
                    <p className="text-sm text-slate-700 mb-2 line-clamp-2">{interaction.content}</p>
                    {analysis && (
                      <div className="mt-2 p-3 bg-medical-50 border border-medical-200 rounded-lg">
                        <p className="text-xs text-medical-700 font-medium mb-1 flex items-center gap-1">
                          <BrainCircuit size={12} />
                          AI 分析与建议回复
                        </p>
                        <p className="text-xs text-slate-700">{analysis.ai_reply}</p>
                      </div>
                    )}
                  </div>
                  <StatusBadge status={interaction.status === 'replied' ? 'processed' : 'pending'} />
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
