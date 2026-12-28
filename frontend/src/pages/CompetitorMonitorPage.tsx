import { useState, useEffect } from 'react';
import { Monitor, TrendingUp, Eye, BarChart3, Search, Plus, AlertTriangle } from 'lucide-react';
import { competitorAPI, competitorServiceAPI } from '../services/api';
import StatCard from '../components/StatCard';
import StatusBadge from '../components/StatusBadge';
import EmptyState from '../components/EmptyState';
import type { CompetitorProduct, CompetitorTrend } from '../types';
import { PageHeading } from '../editorial/Workspace';

export default function CompetitorMonitorPage() {
  const [loading, setLoading] = useState(true);
  const [competitors, setCompetitors] = useState<CompetitorProduct[]>([]);
  const [trends, setTrends] = useState<CompetitorTrend[]>([]);
  const [stats, setStats] = useState({ total_competitors: 0, monitoring_count: 0, alert_count: 0, trending_count: 0 });
  const [showAddMonitor, setShowAddMonitor] = useState(false);
  const [monitorName, setMonitorName] = useState('');
  const [monitorCompany, setMonitorCompany] = useState('');
  const [monitorCategory, setMonitorCategory] = useState('');

  // Deep analysis state
  const [searchName, setSearchName] = useState('');
  const [searchPlatform, setSearchPlatform] = useState('');
  const [searchLoading, setSearchLoading] = useState(false);
  const [analysisData, setAnalysisData] = useState<{
    content: { name: string; mentions: number; engagement: number }[] | null;
    sentiment: { positive: number; neutral: number; negative: number; summary?: string } | null;
    strategy: { name: string; market_share: number; strategy: string; status: string }[] | null;
  }>({ content: null, sentiment: null, strategy: null });

  useEffect(() => {
    Promise.all([
      competitorAPI.getProducts().catch(() => []),
      competitorServiceAPI.getTrends().catch(() => []),
      competitorAPI.getStats().catch(() => ({ total_competitors: 0, monitoring_count: 0, alert_count: 0, trending_count: 0 })),
    ]).then(([prods, tr, st]) => {
      setCompetitors(prods);
      setTrends(tr);
      setStats(st);
      setLoading(false);
    });
  }, []);

  const handleAddMonitor = () => {
    if (!monitorName.trim()) return;
    competitorAPI.addProduct(monitorName, monitorCompany, monitorCategory, '已获批').then(() => {
      setMonitorName('');
      setMonitorCompany('');
      setMonitorCategory('');
      setShowAddMonitor(false);
      competitorAPI.getProducts().then(setCompetitors);
      competitorAPI.getStats().then(setStats);
    }).catch(() => setShowAddMonitor(false));
  };

  const handleDeepSearch = async () => {
    if (!searchName.trim()) return;
    setSearchLoading(true);
    try {
      const trendData: (CompetitorTrend & { competitor_name?: string; engagement_rate?: number })[] =
        await competitorServiceAPI.getTrends().catch(() => []);

      // Content analysis: use trend data
      const contentItems = Array.isArray(trendData) ? trendData.slice(0, 6).map((t, i: number) => ({
        name: t.competitor_name || `竞品 ${i + 1}`,
        mentions: t.mention_count || 0,
        engagement: t.engagement_rate || 0,
      })) : [];

      // Sentiment analysis: derive from trends
      const positiveCount = Array.isArray(trendData) ? trendData.filter(t => t.sentiment === 'positive').length : 0;
      const negativeCount = Array.isArray(trendData) ? trendData.filter(t => t.sentiment === 'negative').length : 0;
      const neutralCount = Array.isArray(trendData) ? trendData.length - positiveCount - negativeCount : 0;

      // Strategy comparison: use competitors data
      const strategyItems = competitors.slice(0, 5).map(c => ({
        name: c.name,
        market_share: c.market_share || 0,
        strategy: c.category || '综合',
        status: c.approval_status || '已获批',
      }));

      setAnalysisData({
        content: contentItems,
        sentiment: { positive: positiveCount, neutral: neutralCount, negative: negativeCount },
        strategy: strategyItems,
      });
    } catch {
      // Silently handle errors
    } finally {
      setSearchLoading(false);
    }
  };


  if (loading) {
    return (
      <div className="space-y-4">
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          {[...Array(4)].map((_, i) => (
            <div key={i} className="bg-white rounded-xl border border-slate-200 p-4 animate-pulse">
              <div className="h-3 w-16 bg-slate-200 rounded mb-2" />
              <div className="h-6 w-12 bg-slate-200 rounded" />
            </div>
          ))}
        </div>
        <div className="flex items-center justify-center py-20">
          <div className="w-8 h-8 border-2 border-brand-500 border-t-transparent rounded-full animate-spin" />
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <PageHeading
        title="竞品监控"
        description="AI 数据提取、热点监控、舆情情感分析"
        action={<button
          onClick={() => setShowAddMonitor(true)}
          className="flex items-center gap-1.5 px-3 py-1.5 bg-brand-500 text-white text-xs font-medium rounded-lg hover:bg-brand-600 transition-colors"
        >
          <Plus size={14} /> 添加监控
        </button>}
      />

      {/* Stats Cards */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <StatCard title="监控竞品数" value={stats.total_competitors} icon={Monitor} color="text-medical-600" bgColor="bg-medical-50" />
        <StatCard title="平均提及量" value={trends.length > 0 ? Math.round(trends.reduce((s, t) => s + (t.mention_count || 0), 0) / trends.length) : 0} icon={TrendingUp} color="text-health-600" bgColor="bg-health-50" />
        <StatCard title="舆情告警" value={stats.alert_count} icon={AlertTriangle} color="text-alert-600" bgColor="bg-alert-50" />
        <StatCard title="趋势上升" value={stats.trending_count} icon={BarChart3} color="text-warning-600" bgColor="bg-warning-50" />
      </div>

      {/* Alert Banner */}
      {stats.alert_count > 0 && (
        <div className="animate-fadeIn bg-alert-50 border border-alert-500/20 rounded-xl p-4 flex items-center gap-3">
          <AlertTriangle size={20} className="text-alert-600 flex-shrink-0" />
          <div>
            <p className="text-sm font-semibold text-alert-700">竞品舆情告警</p>
            <p className="text-xs text-slate-500">{stats.alert_count} 个竞品需要关注</p>
          </div>
        </div>
      )}

      {/* Add Monitor Dialog */}
      {showAddMonitor && (
        <div className="animate-fadeIn bg-white rounded-xl border border-brand-500/30 p-4 shadow-lg shadow-brand-100/50">
          <h3 className="text-sm font-semibold text-slate-900 mb-3">添加竞品监控</h3>
          <div className="flex gap-3">
            <input
              type="text"
              value={monitorName}
              onChange={(e) => setMonitorName(e.target.value)}
              placeholder="竞品药品名称"
              className="flex-1 px-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500/30"
              onKeyDown={(e) => e.key === 'Enter' && handleAddMonitor()}
            />
            <input
              type="text"
              value={monitorCompany}
              onChange={(e) => setMonitorCompany(e.target.value)}
              placeholder="药企名称"
              className="flex-1 px-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500/30"
            />
            <input
              type="text"
              value={monitorCategory}
              onChange={(e) => setMonitorCategory(e.target.value)}
              placeholder="治疗领域"
              className="flex-1 px-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500/30"
            />
            <button onClick={handleAddMonitor} className="px-4 py-2 bg-brand-500 text-white text-sm font-medium rounded-lg hover:bg-brand-600 transition-colors">
              确认添加
            </button>
            <button onClick={() => { setShowAddMonitor(false); setMonitorName(''); setMonitorCompany(''); setMonitorCategory(''); }} className="px-4 py-2 bg-slate-100 text-slate-600 text-sm font-medium rounded-lg hover:bg-slate-200 transition-colors">
              取消
            </button>
          </div>
        </div>
      )}

      {/* Competitor Overview Table */}
      <div className="bg-white rounded-xl border border-slate-200 overflow-hidden">
        <div className="p-4 border-b border-slate-100">
          <h3 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
            <Monitor size={16} className="text-medical-600" />
            监控竞品总览
          </h3>
        </div>
        {competitors.length === 0 ? (
          <EmptyState title="暂无监控数据" description='点击"添加监控"开始追踪竞品' actionLabel="添加竞品" onAction={() => setShowAddMonitor(true)} />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-slate-100">
                  <th className="text-left px-4 py-3 text-xs font-medium text-slate-500 uppercase">竞品名称</th>
                  <th className="text-left px-4 py-3 text-xs font-medium text-slate-500 uppercase">药企</th>
                  <th className="text-left px-4 py-3 text-xs font-medium text-slate-500 uppercase">治疗领域</th>
                  <th className="text-right px-4 py-3 text-xs font-medium text-slate-500 uppercase">市场份额</th>
                  <th className="text-center px-4 py-3 text-xs font-medium text-slate-500 uppercase">审批状态</th>
                  <th className="text-center px-4 py-3 text-xs font-medium text-slate-500 uppercase">状态</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-50">
                {competitors.map((item, i) => {
                  const marketShare = item.market_share || 0;
                  const isHighShare = marketShare >= 20;
                  return (
                    <tr key={item.id || i} className="hover:bg-slate-50 transition-colors">
                      <td className="px-4 py-3 text-slate-900 font-medium">{item.name}</td>
                      <td className="px-4 py-3 text-slate-500">{item.company || '-'}</td>
                      <td className="px-4 py-3 text-slate-500">{item.category || '-'}</td>
                      <td className="px-4 py-3 text-right">
                        <span className={`font-semibold ${isHighShare ? 'text-health-600' : 'text-slate-700'}`}>
                          {marketShare}%
                        </span>
                      </td>
                      <td className="px-4 py-3 text-center">
                        <span className={`text-xs font-medium ${
                          item.approval_status === '已获批' ? 'text-health-600' :
                          item.approval_status === '审批中' ? 'text-warning-600' :
                          'text-alert-600'
                        }`}>
                          {item.approval_status || '-'}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-center">
                        <StatusBadge status={item.status || 'monitoring'} />
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Deep Analysis Search */}
      <div className="bg-white rounded-xl border border-slate-200 overflow-hidden">
        <div className="p-4 border-b border-slate-100">
          <h3 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
            <Search size={16} className="text-brand-500" />
            深度分析
          </h3>
        </div>
        <div className="p-4 flex flex-col sm:flex-row gap-3">
          <input
            type="text"
            value={searchName}
            onChange={(e) => setSearchName(e.target.value)}
            placeholder="输入竞品名称"
            className="flex-1 px-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500/30"
            onKeyDown={(e) => e.key === 'Enter' && handleDeepSearch()}
          />
          <select
            value={searchPlatform}
            onChange={(e) => setSearchPlatform(e.target.value)}
            className="px-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500/30 bg-white text-slate-700"
          >
            <option value="">全部平台</option>
            <option value="douyin">抖音</option>
            <option value="xiaohongshu">小红书</option>
            <option value="wechat">微信</option>
            <option value="video_account">视频号</option>
          </select>
          <button
            onClick={handleDeepSearch}
            disabled={searchLoading}
            className="flex items-center gap-1 px-4 py-2 bg-brand-500 text-white text-sm font-medium rounded-lg hover:bg-brand-600 transition-colors disabled:opacity-50"
          >
            <Search size={14} /> {searchLoading ? '查询中...' : '查询竞品'}
          </button>
        </div>
      </div>

      {/* Three-column Analysis Panel */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        {/* Content Analysis */}
        <div className="bg-white rounded-xl border border-slate-200 overflow-hidden">
          <div className="p-4 border-b border-slate-100">
            <h3 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
              <TrendingUp size={16} className="text-health-600" />
              竞品内容分析
            </h3>
          </div>
          {!analysisData.content ? (
            <EmptyState title="暂无内容数据" description="查询竞品后查看内容分析" />
          ) : analysisData.content.length === 0 ? (
            <div className="p-4 text-center text-sm text-slate-400">未找到相关内容数据</div>
          ) : (
            <div className="divide-y divide-slate-50">
              {analysisData.content.map((item, i: number) => (
                <div key={i} className="p-3 flex items-center justify-between hover:bg-slate-50 transition-colors">
                  <div>
                    <p className="text-sm font-medium text-slate-900">{item.name}</p>
                    <p className="text-xs text-slate-400">提及量: {item.mentions}</p>
                  </div>
                  <div className="text-right">
                    <p className="text-sm font-semibold text-slate-900">{item.engagement}%</p>
                    <p className="text-xs text-slate-400">互动率</p>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Sentiment Analysis */}
        <div className="bg-white rounded-xl border border-slate-200 overflow-hidden">
          <div className="p-4 border-b border-slate-100">
            <h3 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
              <Eye size={16} className="text-medical-600" />
              舆情情感分析
            </h3>
          </div>
          {!analysisData.sentiment ? (
            <EmptyState title="暂无舆情数据" description="查询竞品后查看情感分析" />
          ) : (
            <div className="p-4 space-y-3">
              <div className="flex justify-between text-sm">
                <span className="text-slate-500">正面情感</span>
                <span className="text-health-600 font-semibold">{analysisData.sentiment.positive}</span>
              </div>
              <div className="flex justify-between text-sm">
                <span className="text-slate-500">中性情感</span>
                <span className="text-slate-700 font-semibold">{analysisData.sentiment.neutral}</span>
              </div>
              <div className="flex justify-between text-sm">
                <span className="text-slate-500">负面情感</span>
                <span className="text-alert-600 font-semibold">{analysisData.sentiment.negative}</span>
              </div>
              {/* Sentiment bar */}
              <div className="h-2 bg-slate-100 rounded-full overflow-hidden flex">
                <div className="bg-health-500 h-full" style={{ width: `${(analysisData.sentiment.positive / Math.max(analysisData.sentiment.positive + analysisData.sentiment.neutral + analysisData.sentiment.negative, 1)) * 100}%` }} />
                <div className="bg-slate-300 h-full" style={{ width: `${(analysisData.sentiment.neutral / Math.max(analysisData.sentiment.positive + analysisData.sentiment.neutral + analysisData.sentiment.negative, 1)) * 100}%` }} />
                <div className="bg-alert-500 h-full" style={{ width: `${(analysisData.sentiment.negative / Math.max(analysisData.sentiment.positive + analysisData.sentiment.neutral + analysisData.sentiment.negative, 1)) * 100}%` }} />
              </div>
              {analysisData.sentiment.summary && (
                <p className="text-xs text-slate-400 mt-3 pt-3 border-t border-slate-100">{analysisData.sentiment.summary}</p>
              )}
            </div>
          )}
        </div>

        {/* Strategy Comparison */}
        <div className="bg-white rounded-xl border border-slate-200 overflow-hidden">
          <div className="p-4 border-b border-slate-100">
            <h3 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
              <BarChart3 size={16} className="text-warning-600" />
              策略对比
            </h3>
          </div>
          {!analysisData.strategy ? (
            <EmptyState title="暂无对比数据" description="查询竞品后查看策略差异" />
          ) : analysisData.strategy.length === 0 ? (
            <div className="p-4 text-center text-sm text-slate-400">未找到策略对比数据</div>
          ) : (
            <div className="divide-y divide-slate-50">
              {analysisData.strategy.map((item, i: number) => (
                <div key={i} className="p-3">
                  <div className="flex items-center justify-between mb-1">
                    <p className="text-sm font-medium text-slate-900">{item.name}</p>
                    <span className={`text-xs font-medium px-2 py-0.5 rounded-full ${
                      item.status === '已获批' ? 'bg-health-50 text-health-600' :
                      item.status === '审批中' ? 'bg-warning-50 text-warning-600' :
                      'bg-alert-50 text-alert-600'
                    }`}>
                      {item.status}
                    </span>
                  </div>
                  <div className="flex items-center gap-2">
                    <div className="flex-1 h-1.5 bg-slate-100 rounded-full overflow-hidden">
                      <div className="h-full bg-brand-500 rounded-full" style={{ width: `${Math.min(item.market_share, 100)}%` }} />
                    </div>
                    <span className="text-xs text-slate-500">{item.market_share}%</span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
