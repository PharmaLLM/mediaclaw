import { useState, useMemo, useCallback } from 'react';
import {
  Users, Shield, BookOpen, Activity, Zap, AlertTriangle, Clock,
  Sparkles, CheckCircle, XCircle, Search,
  BarChart3, MessageCircle, Reply, FileText,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import { collaborationAPI } from '../services/api';
import { useAppStore } from '../store';
import { useDashboardData } from '../hooks/useDashboardData';
import StatCard from '../components/StatCard';
import { PageHeading } from '../editorial/Workspace';
import { riskConfig } from '../constants/risk';
import { formatRelativeTime } from '../utils/format';
import type { CollaborationSession } from '../types';

const eventIcons: Record<string, typeof Activity> = {
  comment_scraped: Activity,
  ai_reply_generated: Zap,
  ad_optimization: BarChart3,
  inventory_alert: AlertTriangle,
  content_generated: Sparkles,
};

export default function DashboardPage() {
  const { metrics, contentCount, agents, events, pendingApprovals, guardStats, kbDocs, loading, error } = useDashboardData();
  const [collabInput, setCollabInput] = useState('');
  const [collabLoading, setCollabLoading] = useState(false);
  const [collabResult, setCollabResult] = useState<CollaborationSession | null>(null);
  const [eventFilter, setEventFilter] = useState('');

  const addToast = useAppStore((s) => s.addToast);

  const handleCollaboration = useCallback(async () => {
    if (!collabInput.trim() || collabLoading) return;
    setCollabLoading(true);
    setCollabResult(null);
    try {
      const result: CollaborationSession | { success: false; error: string } = await collaborationAPI.execute(collabInput);
      if ('success' in result) throw new Error(result.error);
      setCollabResult(result);
    } catch (error) {
      console.error('Collaboration failed:', error);
      addToast({ type: 'alert', title: '协作执行失败', message: '多 Agent 协作任务执行出错，请重试' });
    } finally {
      setCollabLoading(false);
    }
  }, [collabInput, collabLoading, addToast]);

  const filteredEvents = useMemo(() =>
    eventFilter
      ? events?.filter(e => e.event_type.toLowerCase().includes(eventFilter.toLowerCase()))
      : events,
    [events, eventFilter]
  );

  const categories = useMemo(() =>
    [...new Set(kbDocs?.map(d => d.category || 'general'))],
    [kbDocs]
  );

  const enabledAgentCount = useMemo(() =>
    agents?.filter(a => a.enabled).length,
    [agents]
  );

  if (loading) {
    return (
      <div className="space-y-4">
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          {[...Array(4)].map((_, i) => (
            <div key={i} className="bg-white rounded-xl border border-slate-200/60 p-4 animate-pulse">
              <div className="h-3 w-16 bg-slate-100 rounded mb-2" />
              <div className="h-6 w-12 bg-slate-100 rounded" />
            </div>
          ))}
        </div>
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
          <div className="lg:col-span-2 h-64 bg-white rounded-xl border border-slate-200/60 animate-pulse" />
          <div className="h-64 bg-white rounded-xl border border-slate-200/60 animate-pulse" />
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <PageHeading title="全局业务总览" description="查看互动、会话、审批和内容资产的当日概况。" action={<Link className="editorial-button" to="/content-workbench">内容工作台</Link>} />
      {error && <p role="status" className="editorial-notice">{error}</p>}

      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <StatCard title="近期待回复" value={metrics?.pendingComments ?? '—'} icon={MessageCircle} color="text-medical-600" bgColor="bg-medical-50" />
        <StatCard title="近期回复率" value={metrics?.totalComments ? `${metrics.autoReplyRate}%` : '—'} icon={Reply} color="text-health-600" bgColor="bg-health-50" />
        <StatCard title="活跃会话" value={metrics?.activeSessions ?? '—'} icon={Users} color="text-medical-600" bgColor="bg-medical-50" />
        <StatCard title="内容数量" value={contentCount ?? '—'} icon={FileText} color="text-warning-600" bgColor="bg-warning-50" />
      </div>

      {pendingApprovals && pendingApprovals.length > 0 && (
        <div className="animate-fadeIn bg-warning-50 border border-warning-200 rounded-xl p-4">
          <div className="flex items-center gap-2 mb-3">
            <AlertTriangle size={18} className="text-warning-600" />
            <h3 className="text-sm font-semibold text-warning-800">
              待审批操作 ({pendingApprovals.length})
            </h3>
          </div>
          <div className="space-y-2">
            {pendingApprovals.slice(0, 3).map((item) => {
              const rc = riskConfig[item.risk_level] || riskConfig.low;
              return (
                <div key={item.id} className="flex items-center justify-between bg-white/60 rounded-lg px-3 py-2 border border-slate-100">
                  <div className="flex items-center gap-2 min-w-0 flex-1">
                    <span className={`px-1.5 py-0.5 text-[10px] rounded ${rc.bg} ${rc.color}`}>
                      {rc.label}
                    </span>
                    <span className="text-xs text-slate-700 truncate">{item.agent}</span>
                    <span className="text-xs text-slate-500 truncate flex-1">{item.description}</span>
                  </div>
                  <span className="text-xs text-slate-400 ml-2">{formatRelativeTime(item.created_at)}</span>
                </div>
              );
            })}
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="lg:col-span-2 bg-white rounded-xl border border-slate-200/60 shadow-sm p-4">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-semibold text-slate-900">AI Agent 状态</h3>
            <span className="text-xs text-slate-500">{enabledAgentCount === undefined ? '暂不可用' : `${enabledAgentCount} 个已启用`}</span>
          </div>
          <div className="grid grid-cols-2 md:grid-cols-3 gap-3">
            {!agents?.length ? (
              <div className="col-span-full text-center py-8 text-slate-400 text-sm">{agents ? '暂无 Agent' : 'Agent 列表暂不可用'}</div>
            ) : (
              agents.map((agent) => (
                <div
                  key={agent.id}
                  className="p-3 rounded-xl border border-slate-200/60 hover:border-medical-200 transition-colors"
                >
                  <div className="flex items-center justify-between mb-1">
                    <span className="text-sm font-medium text-slate-900 truncate">{agent.display_name || agent.name}</span>
                    <span className={`w-2 h-2 rounded-full ${agent.enabled ? 'bg-health-500' : 'bg-slate-200'}`} />
                  </div>
                  <p className="text-xs text-slate-500 truncate">{agent.description}</p>
                </div>
              ))
            )}
          </div>
        </div>

        <div className="space-y-4">
          <div className="bg-white rounded-xl border border-slate-200/60 shadow-sm p-4">
            <div className="flex items-center gap-2 mb-3">
              <Shield size={16} className="text-warning-600" />
              <h3 className="text-sm font-semibold text-slate-900">安全护栏</h3>
            </div>
            <div className="space-y-2 text-xs">
              <div className="flex justify-between">
                <span className="text-slate-500">总检测次数</span>
                <span className="text-slate-900">{guardStats?.total_checks ?? '—'}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">拦截次数</span>
                <span className="text-alert-600">{guardStats?.blocks ?? '—'}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">通过率</span>
                <span className="text-health-600">{guardStats?.total_checks ? `${(guardStats.pass_rate * 100).toFixed(1)}%` : '—'}</span>
              </div>
            </div>
          </div>

          <div className="bg-white rounded-xl border border-slate-200/60 shadow-sm p-4">
            <div className="flex items-center gap-2 mb-3">
              <BookOpen size={16} className="text-medical-600" />
              <h3 className="text-sm font-semibold text-slate-900">知识库</h3>
            </div>
            <div className="space-y-2 text-xs">
              <div className="flex justify-between">
                <span className="text-slate-500">文档总数</span>
                <span className="text-slate-900">{kbDocs?.length ?? '—'}</span>
              </div>
              {categories.length > 0 && (
                <div className="flex flex-wrap gap-1 mt-2">
                  {categories.map((cat: string) => (
                    <span key={cat} className="px-2 py-0.5 bg-medical-50 text-medical-700 rounded-full text-[10px]">
                      {cat}
                    </span>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="bg-white rounded-xl border border-slate-200/60 shadow-sm p-4">
          <div className="flex items-center justify-between mb-3">
            <div className="flex items-center gap-2">
              <Activity size={16} className="text-medical-600" />
              <h3 className="text-sm font-semibold text-slate-900">近期活动流</h3>
            </div>
            <div className="flex items-center gap-2">
              <Search size={14} className="text-slate-400" />
              <input
                type="text"
                value={eventFilter}
                onChange={(e) => setEventFilter(e.target.value)}
                placeholder="筛选事件..."
                aria-label="筛选事件"
                className="w-32 px-2 py-1 text-xs bg-slate-50 border border-slate-200 rounded focus:outline-none focus:ring-1 focus:ring-medical-500/30"
              />
            </div>
          </div>
          {!filteredEvents?.length ? (
            <div className="text-center py-8 text-slate-400 text-xs">{filteredEvents ? '暂无活动记录' : '活动流暂不可用'}</div>
          ) : (
            <div className="space-y-2 max-h-80 overflow-y-auto">
              {filteredEvents.map((event) => {
                const Icon = eventIcons[event.event_type] || Activity;
                return (
                  <div
                    key={event.id}
                    className="animate-fadeIn flex items-center gap-3 p-2 rounded-lg hover:bg-slate-50 transition-colors"
                  >
                    <div className="p-1.5 bg-slate-100 rounded text-slate-500 flex-shrink-0">
                      <Icon size={14} />
                    </div>
                    <div className="flex-1 min-w-0">
                      <p className="text-xs text-slate-700 truncate">
                        <span className="text-slate-500 font-medium">{event.event_type}</span>
                        {event.source && <span className="text-slate-400 ml-1">· {event.source}</span>}
                      </p>
                    </div>
                    <span className="text-[10px] text-slate-400 flex-shrink-0">{formatRelativeTime(event.timestamp)}</span>
                  </div>
                );
              })}
            </div>
          )}
        </div>

        <div className="bg-white rounded-xl border border-slate-200/60 shadow-sm p-4">
          <div className="flex items-center gap-2 mb-3">
            <Users size={16} className="text-medical-600" />
            <h3 className="text-sm font-semibold text-slate-900">多 Agent 协作</h3>
          </div>
          <p className="text-xs text-slate-500 mb-3">输入复杂任务，系统将自动分解并分配给专业 Agent 协作完成</p>
          <div className="flex gap-2 mb-3">
            <input
              type="text"
              value={collabInput}
              onChange={(e) => setCollabInput(e.target.value)}
              placeholder="描述你的任务，例如：分析竞品动态并优化内容策略..."
              aria-label="协作任务描述"
              className="flex-1 px-3 py-2 text-sm bg-white border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-medical-500/30"
              onKeyDown={(e) => e.key === 'Enter' && handleCollaboration()}
            />
            <button
              onClick={handleCollaboration}
              disabled={!collabInput.trim() || collabLoading}
              className="px-4 py-2 bg-medical-600 text-white text-sm font-medium rounded-lg hover:bg-medical-500 disabled:opacity-50 disabled:cursor-not-allowed transition-colors flex items-center gap-1.5 shadow-sm"
            >
              {collabLoading ? (
                <div className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
              ) : (
                <Sparkles size={14} />
              )}
              执行
            </button>
          </div>
          {collabResult && (
            <div className="animate-fadeIn mt-3 p-3 bg-slate-50 rounded-lg space-y-2 border border-slate-100">
              <p className="text-xs text-slate-700">{collabResult.summary}</p>
              {collabResult.subtask_results.length > 0 && (
                <div className="space-y-1">
                  {collabResult.subtask_results.map((st) => (
                    <div key={st.id} className="flex items-center gap-2 text-xs">
                      {st.status === 'completed' ? (
                        <CheckCircle size={12} className="text-health-600" />
                      ) : st.status === 'failed' ? (
                        <XCircle size={12} className="text-alert-600" />
                      ) : (
                        <Clock size={12} className="text-warning-600" />
                      )}
                      <span className="text-slate-500">{st.agent}</span>
                      <span className="text-slate-700 flex-1">{st.description}</span>
                    </div>
                  ))}
                </div>
              )}
              {typeof collabResult.duration_ms === 'number' && (
                <p className="text-[10px] text-slate-400">耗时: {Math.round(collabResult.duration_ms)}ms</p>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
