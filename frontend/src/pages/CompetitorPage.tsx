import { useState, useEffect, useMemo } from 'react';
import { Search, TrendingUp, AlertTriangle, Pill } from 'lucide-react';
import { competitorAPI, competitorServiceAPI } from '../services/api';
import StatCard from '../components/StatCard';
import StatusBadge from '../components/StatusBadge';
import EmptyState from '../components/EmptyState';
import LineChart from '../components/charts/LineChart';
import { PageHeading } from '../editorial/Workspace';
import type { CompetitorProduct, CompetitorTrend } from '../types';

export default function CompetitorPage() {
  const [competitors, setCompetitors] = useState<CompetitorProduct[]>([]);
  const [trends, setTrends] = useState<CompetitorTrend[]>([]);
  const [stats, setStats] = useState({ total_competitors: 0, monitoring_count: 0, alert_count: 0, trending_count: 0 });
  const [filter, setFilter] = useState<'all' | 'monitoring' | 'alert'>('all');
  const [showNewCompetitor, setShowNewCompetitor] = useState(false);
  const [newCompetitor, setNewCompetitor] = useState({ name: '', company: '', category: '', approval_status: '已获批' });

  useEffect(() => {
    Promise.all([
      competitorAPI.getProducts().catch(() => []),
      competitorServiceAPI.getTrends().catch(() => []),
      competitorAPI.getStats().catch(() => ({ total_competitors: 0, monitoring_count: 0, alert_count: 0, trending_count: 0 })),
    ]).then(([prods, tr, st]) => {
      setCompetitors(prods);
      setTrends(tr);
      setStats(st);
    });
  }, []);

  const handleAddCompetitor = () => {
    if (!newCompetitor.name.trim()) return;
    competitorAPI.addProduct(
      newCompetitor.name,
      newCompetitor.company,
      newCompetitor.category,
      newCompetitor.approval_status
    ).then(() => {
      setNewCompetitor({ name: '', company: '', category: '', approval_status: '已获批' });
      setShowNewCompetitor(false);
      competitorAPI.getProducts().then(setCompetitors);
    }).catch(() => setShowNewCompetitor(false));
  };

  const filteredCompetitors = useMemo(() => competitors
    .filter(c => filter === 'all' || c.status === filter), [competitors, filter]);


  const statusColors: Record<string, string> = {
    approved: 'text-health-600',
    pending: 'text-warning-600',
    rejected: 'text-alert-600',
  };

  return (
    <div className="space-y-4">
      <PageHeading title="竞品分析" description="监测竞品动态、告警和提及趋势。" />
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <StatCard title="竞品总数" value={stats.total_competitors} icon={Pill} color="text-medical-600" bgColor="bg-medical-50" />
        <StatCard title="监控中" value={stats.monitoring_count} icon={Search} color="text-medical-600" bgColor="bg-medical-50" />
        <StatCard title="告警数量" value={stats.alert_count} icon={AlertTriangle} color="text-alert-600" bgColor="bg-alert-50" />
        <StatCard title="趋势上升" value={stats.trending_count} icon={TrendingUp} color="text-health-600" bgColor="bg-health-50" />
      </div>

      {stats.alert_count > 0 && (
        <div className="animate-fadeIn bg-alert-50 border border-alert-500/20 rounded-xl p-4 flex items-center gap-3">
          <AlertTriangle size={20} className="text-alert-600 flex-shrink-0" />
          <div>
            <p className="text-sm font-semibold text-danger-700">竞品告警</p>
            <p className="text-xs text-slate-500">{stats.alert_count} 个竞品需要关注</p>
          </div>
        </div>
      )}

      <div className="page-toolbar">
        <div className="flex items-center gap-2">
          <button onClick={() => setFilter('all')} className={`px-3 py-1.5 text-xs font-medium rounded-lg transition-colors ${filter === 'all' ? 'bg-brand-600 text-white' : 'bg-slate-100 text-slate-500 hover:bg-slate-200'}`}>
            全部
          </button>
          <button onClick={() => setFilter('monitoring')} className={`px-3 py-1.5 text-xs font-medium rounded-lg transition-colors ${filter === 'monitoring' ? 'bg-brand-600 text-white' : 'bg-slate-100 text-slate-500 hover:bg-slate-200'}`}>
            监控中
          </button>
          <button onClick={() => setFilter('alert')} className={`px-3 py-1.5 text-xs font-medium rounded-lg transition-colors ${filter === 'alert' ? 'bg-brand-600 text-white' : 'bg-slate-100 text-slate-500 hover:bg-slate-200'}`}>
            告警
          </button>
        </div>
        <button onClick={() => setShowNewCompetitor(!showNewCompetitor)} className="flex items-center gap-1 px-3 py-1.5 bg-alert-50 text-alert-600 text-xs font-medium rounded-lg hover:bg-danger-500/20 transition-colors">
          <Search size={14} /> 添加竞品
        </button>
      </div>

      {showNewCompetitor && (
        <div className="animate-fadeIn flex flex-wrap gap-2 p-4 bg-slate-50 rounded-lg">
          <input type="text" value={newCompetitor.name} onChange={(e) => setNewCompetitor({ ...newCompetitor, name: e.target.value })} placeholder="药品名称" aria-label="药品名称" className="flex-1 px-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-medical-500/30" />
          <input type="text" value={newCompetitor.company} onChange={(e) => setNewCompetitor({ ...newCompetitor, company: e.target.value })} placeholder="药企" aria-label="药企" className="flex-1 px-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-medical-500/30" />
          <input type="text" value={newCompetitor.category} onChange={(e) => setNewCompetitor({ ...newCompetitor, category: e.target.value })} placeholder="治疗领域" aria-label="治疗领域" className="flex-1 px-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-medical-500/30" />
          <button onClick={handleAddCompetitor} className="px-4 py-2 bg-brand-500 text-white text-sm font-medium rounded-lg hover:bg-brand-600 transition-colors">添加</button>
        </div>
      )}

      {filteredCompetitors.length === 0 ? (
        <EmptyState title="暂无竞品数据" description="添加竞品开始监测市场动态" actionLabel="添加竞品" onAction={() => setShowNewCompetitor(true)} />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {filteredCompetitors.map((competitor) => (
            <div
              key={competitor.id}
              className="animate-fadeIn p-4 border border-slate-200 rounded-lg hover:border-medical-500/30 transition-colors"
            >
              <div className="flex items-start justify-between mb-3">
                <div>
                  <h3 className="text-sm font-semibold text-slate-900">{competitor.name}</h3>
                  <p className="text-xs text-slate-500">{competitor.company} · {competitor.category}</p>
                </div>
                <StatusBadge status={competitor.status} />
              </div>

              <div className="flex items-center gap-4">
                <div className="flex-1">
                  <div className="flex items-center justify-between text-xs mb-1">
                    <span className="text-slate-400">市场份额</span>
                    <span className="text-slate-700">{competitor.market_share}%</span>
                  </div>
                  <div className="h-1.5 bg-slate-100 rounded-full overflow-hidden">
                    <div className="h-full bg-brand-500 rounded-full transition-all duration-500" style={{ width: `${Math.min(competitor.market_share, 100)}%` }} />
                  </div>
                </div>
                <div className="text-right">
                  <span className={`text-xs font-medium ${statusColors[competitor.approval_status] || 'text-slate-400'}`}>
                    {competitor.approval_status}
                  </span>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      {trends.length > 0 && (
        <div className="bg-white backdrop-blur rounded-xl border border-slate-200 p-4">
          <h3 className="text-sm font-semibold text-slate-800 mb-3 flex items-center gap-2">
            <TrendingUp size={16} className="text-medical-600" />
            竞品提及趋势
          </h3>
          <LineChart
            data={trends.slice(-10).map((t, i) => ({
              name: `T${i + 1}`,
              提及量: t.mention_count,
              情感分: t.sentiment === 'positive' ? 80 : t.sentiment === 'negative' ? 20 : 50,
            }))}
            lines={[
              { key: '提及量', color: '#6366f1', name: '提及量' },
              { key: '情感分', color: '#10b981', name: '情感分' },
            ]}
            height={250}
          />
        </div>
      )}
    </div>
  );
}
