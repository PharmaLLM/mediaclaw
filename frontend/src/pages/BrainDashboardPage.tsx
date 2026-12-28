import { useState, useEffect } from 'react';
import { Target, DollarSign, Shield, TrendingUp, AlertTriangle, Zap, ChevronRight, BarChart3, Sparkles } from 'lucide-react';
import { brainAPI } from '../services/api';
import { PageHeading } from '../editorial/Workspace';

type Strategy = {
  content_strategy?: { focus_topics?: string[]; platform_priority?: string[] };
  key_actions?: string[];
  risk_warnings?: string[];
};
type Budget = {
  allocations: {
    channel: string;
    change_percent: number;
    current_allocation?: number;
    recommended_allocation?: number;
    roi: number;
    rationale: string;
  }[];
  total_allocated?: number;
  expected_overall_roi: number;
};

export default function BrainDashboardPage() {
  const [activeTab, setActiveTab] = useState<'strategy' | 'budget' | 'decision' | 'roi'>('strategy');
  const [strategy, setStrategy] = useState<Strategy | null>(null);
  const [budget, setBudget] = useState<Budget | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    async function fetchCurrentStrategy() {
      try {
        const data = await brainAPI.getCurrentStrategy();
        setStrategy(data?.data);
      } catch (error) {
        console.error('Failed to fetch strategy:', error);
      }
    }
    void fetchCurrentStrategy();
  }, []);

  const handleGenerateStrategy = async () => {
    setLoading(true);
    try {
      const data = await brainAPI.generateStrategy();
      setStrategy(data?.data);
    } catch (error) {
      console.error('Failed to generate strategy:', error);
    } finally {
      setLoading(false);
    }
  };

  const handleAllocateBudget = async () => {
    setLoading(true);
    try {
      const data = await brainAPI.allocateBudget(100000, 5.0);
      setBudget(data?.data);
    } catch (error) {
      console.error('Failed to allocate budget:', error);
    } finally {
      setLoading(false);
    }
  };

  const tabs = [
    { id: 'strategy' as const, label: '全局策略', icon: Target },
    { id: 'budget' as const, label: '预算分配', icon: DollarSign },
    { id: 'decision' as const, label: '自动决策', icon: Zap },
    { id: 'roi' as const, label: 'ROI 优化', icon: TrendingUp },
  ];

  return (
    <div className="space-y-6">
      <PageHeading title="智能中枢" description="策略制定、预算分配、自动决策、ROI 优化" />

      {/* Quick Actions */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        <button
          onClick={handleGenerateStrategy}
          disabled={loading}
          className="bg-white border border-slate-200 rounded-lg p-4 hover:shadow-md transition-all text-left disabled:opacity-50"
        >
          <Target size={20} className="text-medical-500 mb-2" />
          <p className="font-medium text-slate-900 text-sm">生成策略</p>
          <p className="text-xs text-slate-500 mt-1">本周全局策略</p>
        </button>
        <button
          onClick={handleAllocateBudget}
          disabled={loading}
          className="bg-white border border-slate-200 rounded-lg p-4 hover:shadow-md transition-all text-left disabled:opacity-50"
        >
          <DollarSign size={20} className="text-green-500 mb-2" />
          <p className="font-medium text-slate-900 text-sm">预算分配</p>
          <p className="text-xs text-slate-500 mt-1">AI 优化分配方案</p>
        </button>
        <div className="bg-white border border-slate-200 rounded-lg p-4 text-left">
          <Shield size={20} className="text-amber-500 mb-2" />
          <p className="font-medium text-slate-900 text-sm">合规状态</p>
          <p className="text-xs text-slate-500 mt-1">实时监控</p>
        </div>
        <div className="bg-white border border-slate-200 rounded-lg p-4 text-left">
          <AlertTriangle size={20} className="text-red-500 mb-2" />
          <p className="font-medium text-slate-900 text-sm">告警中心</p>
          <p className="text-xs text-slate-500 mt-1">自动干预</p>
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
          {activeTab === 'strategy' && (
            <div className="space-y-6">
              {strategy?.content_strategy && (
                <>
                  <div>
                    <h3 className="font-semibold text-slate-900 mb-3">本周内容策略</h3>
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                      <div className="bg-medical-50 rounded-lg p-4">
                        <p className="font-medium text-medical-700 mb-2">重点选题方向</p>
                        <ul className="space-y-1">
                          {strategy.content_strategy.focus_topics?.map((topic: string, i: number) => (
                            <li key={i} className="text-sm text-medical-600 flex items-center gap-2">
                              <ChevronRight size={12} />
                              {topic}
                            </li>
                          ))}
                        </ul>
                      </div>
                      <div className="bg-blue-50 rounded-lg p-4">
                        <p className="font-medium text-blue-700 mb-2">平台优先级</p>
                        <ul className="space-y-1">
                          {strategy.content_strategy.platform_priority?.map((p: string, i: number) => (
                            <li key={i} className="text-sm text-blue-600 flex items-center gap-2">
                              <span className="w-5 h-5 rounded-full bg-blue-200 flex items-center justify-center text-xs font-bold">{i + 1}</span>
                              {p}
                            </li>
                          ))}
                        </ul>
                      </div>
                    </div>
                  </div>
                  <div>
                    <h3 className="font-semibold text-slate-900 mb-3">关键行动项</h3>
                    <div className="space-y-2">
                      {strategy.key_actions?.map((action: string, i: number) => (
                        <div key={i} className="bg-white border border-slate-200 rounded p-3 flex items-center gap-3">
                          <Sparkles size={14} className="text-purple-500" />
                          <span className="text-sm text-slate-700">{action}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                  {strategy.risk_warnings && (
                    <div>
                      <h3 className="font-semibold text-slate-900 mb-3">风险预警</h3>
                      <div className="space-y-2">
                        {strategy.risk_warnings.map((warning: string, i: number) => (
                          <div key={i} className="bg-amber-50 border border-amber-200 rounded p-3 flex items-center gap-3">
                            <AlertTriangle size={14} className="text-amber-500" />
                            <span className="text-sm text-amber-700">{warning}</span>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                </>
              )}
              {!strategy && (
                <div className="text-center py-12">
                  <Target size={40} className="mx-auto text-slate-300 mb-3" />
                  <p className="text-slate-500 mb-4">暂无策略数据</p>
                  <button
                    onClick={handleGenerateStrategy}
                    disabled={loading}
                    className="px-6 py-2 bg-medical-500 text-white rounded-lg hover:bg-medical-600 disabled:opacity-50"
                  >
                    生成策略
                  </button>
                </div>
              )}
            </div>
          )}

          {activeTab === 'budget' && (
            <div className="space-y-6">
              {budget?.allocations && (
                <>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    {budget.allocations.map((alloc, i: number) => (
                      <div key={i} className="bg-white border border-slate-200 rounded-lg p-4">
                        <div className="flex items-center justify-between mb-2">
                          <h4 className="font-medium text-slate-900">{alloc.channel}</h4>
                          <span className={`text-sm font-bold ${alloc.change_percent > 0 ? 'text-green-600' : alloc.change_percent < 0 ? 'text-red-600' : 'text-slate-600'}`}>
                            {alloc.change_percent > 0 ? '+' : ''}{alloc.change_percent}%
                          </span>
                        </div>
                        <div className="flex justify-between text-sm text-slate-600 mb-2">
                          <span>当前：¥{alloc.current_allocation?.toLocaleString()}</span>
                          <span>推荐：¥{alloc.recommended_allocation?.toLocaleString()}</span>
                        </div>
                        <div className="bg-slate-50 rounded p-2">
                          <p className="text-xs text-slate-500">预期 ROI：{alloc.roi}</p>
                          <p className="text-xs text-slate-500">{alloc.rationale}</p>
                        </div>
                      </div>
                    ))}
                  </div>
                  <div className="bg-green-50 rounded-lg p-4">
                    <p className="font-medium text-green-700">总分配金额：¥{budget.total_allocated?.toLocaleString()}</p>
                    <p className="text-sm text-green-600">预期整体 ROI：{budget.expected_overall_roi}</p>
                  </div>
                </>
              )}
              {!budget && (
                <div className="text-center py-12">
                  <DollarSign size={40} className="mx-auto text-slate-300 mb-3" />
                  <p className="text-slate-500 mb-4">暂无预算分配方案</p>
                  <button
                    onClick={handleAllocateBudget}
                    disabled={loading}
                    className="px-6 py-2 bg-green-500 text-white rounded-lg hover:bg-green-600 disabled:opacity-50"
                  >
                    生成分配方案
                  </button>
                </div>
              )}
            </div>
          )}

          {activeTab === 'decision' && (
            <div className="space-y-4">
              <div className="bg-blue-50 rounded-lg p-4">
                <h3 className="font-medium text-blue-700 mb-2">自动决策规则</h3>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-sm text-blue-600">
                  <p className="flex items-center gap-2"><Shield size={14} />负面舆情干预</p>
                  <p className="flex items-center gap-2"><AlertTriangle size={14} />内容异常下架</p>
                  <p className="flex items-center gap-2"><BarChart3 size={14} />预算超支预警</p>
                  <p className="flex items-center gap-2"><TrendingUp size={14} />互动率异常告警</p>
                </div>
              </div>
              <p className="text-sm text-slate-500 text-center">自动决策引擎已就绪，检测到异常时将自动触发</p>
            </div>
          )}

          {activeTab === 'roi' && (
            <div className="space-y-4">
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
                {[
                  { label: '内容 ROI', value: 1.2, color: 'blue' },
                  { label: 'KOL ROI', value: 2.1, color: 'green' },
                  { label: '投流 ROI', value: 0.9, color: 'amber' },
                  { label: '私域 ROI', value: 1.5, color: 'purple' },
                ].map((item) => (
                  <div key={item.label} className="bg-white border border-slate-200 rounded-lg p-4">
                    <p className="text-sm text-slate-500 mb-1">{item.label}</p>
                    <p className={`text-3xl font-bold text-${item.color}-600`}>{item.value}</p>
                    {item.value < 1.0 && (
                      <p className="text-xs text-red-500 mt-1">低于盈亏平衡</p>
                    )}
                  </div>
                ))}
              </div>
              <div className="bg-green-50 rounded-lg p-4">
                <h4 className="font-medium text-green-700 mb-2">优化建议</h4>
                <ul className="space-y-1 text-sm text-green-600">
                  <li>• 暂停低效投流渠道，优化定向策略</li>
                  <li>• 增加 KOL 合作预算，扩大优质达人池</li>
                  <li>• 持续投入患者运营，建立长期复购模型</li>
                </ul>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
