import { useCallback, useState, useEffect } from 'react';
import { Brain, Zap, MessageSquare, Shield, TrendingUp, Target, CheckCircle, AlertTriangle, Clock, ChevronRight, BarChart3, Sparkles, MemoryStick } from 'lucide-react';
import { aiNativeAPI } from '../services/api';

type MemoryStats = { total_memories: number; avg_importance: number; by_type?: Record<string, number> };
type TaskStats = { total_plans: number; total_subtasks: number; completion_rate: number; by_status?: Record<string, number> };
type MessageStats = { total_messages: number; pending: number; read: number; by_type?: Record<string, number> };
type CorrectionStats = { total_corrections: number; successful: number; success_rate: number };
type NativeStatus = {
  data?: {
    agents?: string[];
    memory_stats?: MemoryStats;
    task_planner_stats?: TaskStats;
    message_stats?: MessageStats;
    self_correction_stats?: CorrectionStats;
  };
};

export default function AINativePage() {
  const [activeTab, setActiveTab] = useState<'overview' | 'memory' | 'tasks' | 'messages' | 'correction'>('overview');
  const [status, setStatus] = useState<NativeStatus | null>(null);
  const [loading, setLoading] = useState(true);

  const fetchStatus = useCallback(() => {
    return aiNativeAPI.getStatus()
      .then(setStatus)
      .catch(error => console.error('Failed to fetch AI-Native status:', error))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    void fetchStatus();
  }, [fetchStatus]);

  const tabs = [
    { id: 'overview' as const, label: '总览', icon: Brain },
    { id: 'memory' as const, label: '记忆系统', icon: MemoryStick },
    { id: 'tasks' as const, label: '任务规划', icon: Target },
    { id: 'messages' as const, label: '消息总线', icon: MessageSquare },
    { id: 'correction' as const, label: '自我修正', icon: Shield },
  ];

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-medical-500" />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 flex items-center gap-3">
            <div className="w-10 h-10 bg-gradient-to-br from-purple-500 to-medical-500 rounded-lg flex items-center justify-center">
              <Brain className="text-white" size={22} />
            </div>
            AI-Native 智能中枢
          </h1>
          <p className="text-slate-500 mt-1">多 Agent 协作、记忆管理、任务规划、自我修正</p>
        </div>
        <button
          onClick={fetchStatus}
          className="px-4 py-2 bg-medical-50 text-medical-600 rounded-lg hover:bg-medical-100 transition-colors text-sm font-medium"
        >
          刷新状态
        </button>
      </div>

      {/* Stats Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white rounded-xl border border-slate-200/60 p-4 shadow-sm">
          <div className="flex items-center gap-3 mb-3">
            <div className="w-8 h-8 rounded-lg bg-blue-50 flex items-center justify-center">
              <Sparkles size={16} className="text-blue-500" />
            </div>
            <span className="text-sm font-medium text-slate-600">Agent 数量</span>
          </div>
          <p className="text-2xl font-bold text-slate-900">{status?.data?.agents?.length || 0}</p>
        </div>

        <div className="bg-white rounded-xl border border-slate-200/60 p-4 shadow-sm">
          <div className="flex items-center gap-3 mb-3">
            <div className="w-8 h-8 rounded-lg bg-green-50 flex items-center justify-center">
              <CheckCircle size={16} className="text-green-500" />
            </div>
            <span className="text-sm font-medium text-slate-600">记忆总数</span>
          </div>
          <p className="text-2xl font-bold text-slate-900">{status?.data?.memory_stats?.total_memories || 0}</p>
        </div>

        <div className="bg-white rounded-xl border border-slate-200/60 p-4 shadow-sm">
          <div className="flex items-center gap-3 mb-3">
            <div className="w-8 h-8 rounded-lg bg-purple-50 flex items-center justify-center">
              <Target size={16} className="text-purple-500" />
            </div>
            <span className="text-sm font-medium text-slate-600">任务计划</span>
          </div>
          <p className="text-2xl font-bold text-slate-900">{status?.data?.task_planner_stats?.total_plans || 0}</p>
        </div>

        <div className="bg-white rounded-xl border border-slate-200/60 p-4 shadow-sm">
          <div className="flex items-center gap-3 mb-3">
            <div className="w-8 h-8 rounded-lg bg-amber-50 flex items-center justify-center">
              <Zap size={16} className="text-amber-500" />
            </div>
            <span className="text-sm font-medium text-slate-600">消息总数</span>
          </div>
          <p className="text-2xl font-bold text-slate-900">{status?.data?.message_stats?.total_messages || 0}</p>
        </div>
      </div>

      {/* Tabs */}
      <div className="bg-white rounded-xl border border-slate-200/60 shadow-sm overflow-hidden">
        <div className="flex border-b border-slate-100 overflow-x-auto">
          {tabs.map((tab) => {
            const Icon = tab.icon;
            return (
              <button
                key={tab.id}
                onClick={() => setActiveTab(tab.id)}
                className={`flex items-center gap-2 px-4 py-3 text-sm font-medium whitespace-nowrap transition-colors ${
                  activeTab === tab.id
                    ? 'text-medical-600 border-b-2 border-medical-500 bg-medical-50/50'
                    : 'text-slate-500 hover:text-slate-700 hover:bg-slate-50'
                }`}
              >
                <Icon size={16} />
                {tab.label}
              </button>
            );
          })}
        </div>

        <div className="p-6">
          {activeTab === 'overview' && <OverviewTab status={status} />}
          {activeTab === 'memory' && <MemoryTab stats={status?.data?.memory_stats} />}
          {activeTab === 'tasks' && <TasksTab stats={status?.data?.task_planner_stats} />}
          {activeTab === 'messages' && <MessagesTab stats={status?.data?.message_stats} />}
          {activeTab === 'correction' && <CorrectionTab stats={status?.data?.self_correction_stats} />}
        </div>
      </div>
    </div>
  );
}

function OverviewTab({ status }: { status: NativeStatus | null }) {
  const agents = status?.data?.agents || [];
  
  return (
    <div className="space-y-6">
      <div>
        <h3 className="text-lg font-semibold text-slate-900 mb-4">AI-Native 架构概览</h3>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="bg-gradient-to-br from-medical-50 to-blue-50 rounded-lg p-4">
            <h4 className="font-medium text-medical-700 mb-2">核心能力</h4>
            <ul className="space-y-2 text-sm text-slate-600">
              <li className="flex items-center gap-2"><ChevronRight size={14} className="text-medical-400" />多 Agent 协作框架</li>
              <li className="flex items-center gap-2"><ChevronRight size={14} className="text-medical-400" />短期/长期/语义记忆系统</li>
              <li className="flex items-center gap-2"><ChevronRight size={14} className="text-medical-400" />基于 SQLite 的轻量消息总线</li>
              <li className="flex items-center gap-2"><ChevronRight size={14} className="text-medical-400" />AI 任务规划与分解</li>
              <li className="flex items-center gap-2"><ChevronRight size={14} className="text-medical-400" />自我修正与质量评估</li>
            </ul>
          </div>
          <div className="bg-gradient-to-br from-purple-50 to-pink-50 rounded-lg p-4">
            <h4 className="font-medium text-purple-700 mb-2">技术栈（零额外依赖）</h4>
            <ul className="space-y-2 text-sm text-slate-600">
              <li className="flex items-center gap-2"><ChevronRight size={14} className="text-purple-400" />SQLite + sqlite-vec（向量存储）</li>
              <li className="flex items-center gap-2"><ChevronRight size={14} className="text-purple-400" />asyncio + queue（异步通信）</li>
              <li className="flex items-center gap-2"><ChevronRight size={14} className="text-purple-400" />TTL Cache（内存缓存）</li>
              <li className="flex items-center gap-2"><ChevronRight size={14} className="text-purple-400" />LLM（DeepSeek/通义千问）</li>
            </ul>
          </div>
        </div>
      </div>

      <div>
        <h3 className="text-lg font-semibold text-slate-900 mb-4">已注册 Agent</h3>
        {agents.length > 0 ? (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
            {agents.map((agent: string, idx: number) => (
              <div key={idx} className="bg-white border border-slate-200 rounded-lg p-4 flex items-center gap-3">
                <div className="w-8 h-8 rounded-full bg-medical-100 flex items-center justify-center">
                  <Brain size={16} className="text-medical-600" />
                </div>
                <div>
                  <p className="font-medium text-slate-900">{agent}</p>
                  <p className="text-xs text-slate-500">已注册</p>
                </div>
              </div>
            ))}
          </div>
        ) : (
          <div className="bg-slate-50 rounded-lg p-8 text-center">
            <Brain size={32} className="mx-auto text-slate-300 mb-2" />
            <p className="text-slate-500">暂无已注册的 Agent</p>
          </div>
        )}
      </div>
    </div>
  );
}

function MemoryTab({ stats }: { stats?: MemoryStats }) {
  return (
    <div className="space-y-6">
      <div>
        <h3 className="text-lg font-semibold text-slate-900 mb-4">记忆系统统计</h3>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div className="bg-white border border-slate-200 rounded-lg p-4">
            <p className="text-sm text-slate-500 mb-1">记忆总数</p>
            <p className="text-3xl font-bold text-slate-900">{stats?.total_memories || 0}</p>
          </div>
          <div className="bg-white border border-slate-200 rounded-lg p-4">
            <p className="text-sm text-slate-500 mb-1">平均重要性</p>
            <p className="text-3xl font-bold text-medical-600">{stats?.avg_importance || 0}</p>
          </div>
          <div className="bg-white border border-slate-200 rounded-lg p-4">
            <p className="text-sm text-slate-500 mb-1">记忆类型</p>
            <p className="text-3xl font-bold text-purple-600">{Object.keys(stats?.by_type || {}).length || 0}</p>
          </div>
        </div>
      </div>

      {stats?.by_type && Object.keys(stats.by_type).length > 0 && (
        <div>
          <h4 className="font-medium text-slate-900 mb-3">记忆类型分布</h4>
          <div className="space-y-2">
            {Object.entries(stats.by_type).map(([type, count]) => (
              <div key={type} className="flex items-center gap-3">
                <span className="text-sm text-slate-600 w-24">{type}</span>
                <div className="flex-1 bg-slate-100 rounded-full h-2">
                  <div
                    className="bg-medical-500 h-2 rounded-full transition-all"
                    style={{ width: `${Math.min((count / stats.total_memories) * 100, 100)}%` }}
                  />
                </div>
                <span className="text-sm font-medium text-slate-900 w-12 text-right">{count}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="bg-blue-50 rounded-lg p-4">
        <h4 className="font-medium text-blue-700 mb-2">记忆系统架构</h4>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-sm">
          <div className="bg-white rounded p-3">
            <p className="font-medium text-slate-900 mb-1">短期记忆</p>
            <p className="text-slate-500">基于 TTL Cache 的会话上下文</p>
          </div>
          <div className="bg-white rounded p-3">
            <p className="font-medium text-slate-900 mb-1">长期记忆</p>
            <p className="text-slate-500">基于 SQLite 持久化存储</p>
          </div>
          <div className="bg-white rounded p-3">
            <p className="font-medium text-slate-900 mb-1">语义记忆</p>
            <p className="text-slate-500">基于 sqlite-vec 向量检索</p>
          </div>
        </div>
      </div>
    </div>
  );
}

function TasksTab({ stats }: { stats?: TaskStats }) {
  return (
    <div className="space-y-6">
      <div>
        <h3 className="text-lg font-semibold text-slate-900 mb-4">任务规划统计</h3>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div className="bg-white border border-slate-200 rounded-lg p-4">
            <p className="text-sm text-slate-500 mb-1">总计划数</p>
            <p className="text-3xl font-bold text-slate-900">{stats?.total_plans || 0}</p>
          </div>
          <div className="bg-white border border-slate-200 rounded-lg p-4">
            <p className="text-sm text-slate-500 mb-1">子任务总数</p>
            <p className="text-3xl font-bold text-slate-900">{stats?.total_subtasks || 0}</p>
          </div>
          <div className="bg-white border border-slate-200 rounded-lg p-4">
            <p className="text-sm text-slate-500 mb-1">完成率</p>
            <p className="text-3xl font-bold text-green-600">{stats?.completion_rate || 0}%</p>
          </div>
        </div>
      </div>

      {stats?.by_status && Object.keys(stats.by_status).length > 0 && (
        <div>
          <h4 className="font-medium text-slate-900 mb-3">任务状态分布</h4>
          <div className="flex flex-wrap gap-3">
            {Object.entries(stats.by_status).map(([status, count]) => (
              <div key={status} className="flex items-center gap-2 bg-slate-50 rounded-lg px-3 py-2">
                <span className={`w-2 h-2 rounded-full ${
                  status === 'completed' ? 'bg-green-500' :
                  status === 'in_progress' ? 'bg-blue-500' :
                  status === 'failed' ? 'bg-red-500' :
                  status === 'planned' ? 'bg-purple-500' :
                  'bg-slate-400'
                }`} />
                <span className="text-sm text-slate-600">{status}</span>
                <span className="text-sm font-bold text-slate-900">{count}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="bg-purple-50 rounded-lg p-4">
        <h4 className="font-medium text-purple-700 mb-2">任务规划能力</h4>
        <div className="space-y-2 text-sm text-slate-600">
          <p className="flex items-center gap-2"><Target size={14} className="text-purple-400" />接收自然语言指令，自动分解为可执行子任务</p>
          <p className="flex items-center gap-2"><Clock size={14} className="text-purple-400" />支持任务依赖关系（DAG）和并行执行</p>
          <p className="flex items-center gap-2"><BarChart3 size={14} className="text-purple-400" />实时追踪任务进度和状态</p>
        </div>
      </div>
    </div>
  );
}

function MessagesTab({ stats }: { stats?: MessageStats }) {
  return (
    <div className="space-y-6">
      <div>
        <h3 className="text-lg font-semibold text-slate-900 mb-4">消息总线统计</h3>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div className="bg-white border border-slate-200 rounded-lg p-4">
            <p className="text-sm text-slate-500 mb-1">消息总数</p>
            <p className="text-3xl font-bold text-slate-900">{stats?.total_messages || 0}</p>
          </div>
          <div className="bg-white border border-slate-200 rounded-lg p-4">
            <p className="text-sm text-slate-500 mb-1">待处理</p>
            <p className="text-3xl font-bold text-amber-600">{stats?.pending || 0}</p>
          </div>
          <div className="bg-white border border-slate-200 rounded-lg p-4">
            <p className="text-sm text-slate-500 mb-1">已读</p>
            <p className="text-3xl font-bold text-green-600">{stats?.read || 0}</p>
          </div>
        </div>
      </div>

      {stats?.by_type && Object.keys(stats.by_type).length > 0 && (
        <div>
          <h4 className="font-medium text-slate-900 mb-3">消息类型分布</h4>
          <div className="space-y-2">
            {Object.entries(stats.by_type).map(([type, count]) => (
              <div key={type} className="flex items-center gap-3">
                <MessageSquare size={14} className="text-slate-400" />
                <span className="text-sm text-slate-600 w-32">{type}</span>
                <div className="flex-1 bg-slate-100 rounded-full h-2">
                  <div
                    className="bg-blue-500 h-2 rounded-full transition-all"
                    style={{ width: `${Math.min((count / stats.total_messages) * 100, 100)}%` }}
                  />
                </div>
                <span className="text-sm font-medium text-slate-900 w-12 text-right">{count}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="bg-blue-50 rounded-lg p-4">
        <h4 className="font-medium text-blue-700 mb-2">消息总线架构</h4>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-sm">
          <div className="bg-white rounded p-3">
            <p className="font-medium text-slate-900 mb-1">发布/订阅模式</p>
            <p className="text-slate-500">支持点对点通信和主题广播</p>
          </div>
          <div className="bg-white rounded p-3">
            <p className="font-medium text-slate-900 mb-1">持久化存储</p>
            <p className="text-slate-500">基于 SQLite，支持消息历史查询</p>
          </div>
        </div>
      </div>
    </div>
  );
}

function CorrectionTab({ stats }: { stats?: CorrectionStats }) {
  return (
    <div className="space-y-6">
      <div>
        <h3 className="text-lg font-semibold text-slate-900 mb-4">自我修正统计</h3>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div className="bg-white border border-slate-200 rounded-lg p-4">
            <p className="text-sm text-slate-500 mb-1">总修正次数</p>
            <p className="text-3xl font-bold text-slate-900">{stats?.total_corrections || 0}</p>
          </div>
          <div className="bg-white border border-slate-200 rounded-lg p-4">
            <p className="text-sm text-slate-500 mb-1">成功次数</p>
            <p className="text-3xl font-bold text-green-600">{stats?.successful || 0}</p>
          </div>
          <div className="bg-white border border-slate-200 rounded-lg p-4">
            <p className="text-sm text-slate-500 mb-1">成功率</p>
            <p className="text-3xl font-bold text-medical-600">{stats?.success_rate || 0}%</p>
          </div>
        </div>
      </div>

      <div className="bg-amber-50 rounded-lg p-4">
        <h4 className="font-medium text-amber-700 mb-2">自我修正机制</h4>
        <div className="space-y-2 text-sm text-slate-600">
          <p className="flex items-center gap-2"><Shield size={14} className="text-amber-400" />AI 输出质量自动评估（6 维度）</p>
          <p className="flex items-center gap-2"><AlertTriangle size={14} className="text-amber-400" />不达标时自动重试并调整 Prompt</p>
          <p className="flex items-center gap-2"><CheckCircle size={14} className="text-amber-400" />最多重试 3 次，失败告警</p>
          <p className="flex items-center gap-2"><TrendingUp size={14} className="text-amber-400" />记录修正历史，持续优化</p>
        </div>
      </div>

      <div>
        <h4 className="font-medium text-slate-900 mb-3">质量评估维度</h4>
        <div className="grid grid-cols-2 md:grid-cols-3 gap-3">
          {['相关性', '准确性', '完整性', '连贯性', '安全性', '可读性'].map((dim) => (
            <div key={dim} className="bg-white border border-slate-200 rounded-lg p-3 text-center">
              <p className="text-sm font-medium text-slate-900">{dim}</p>
              <p className="text-xs text-slate-500 mt-1">0.0 - 1.0 评分</p>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
