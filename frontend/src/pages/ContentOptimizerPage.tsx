import { useState, useEffect } from 'react';
import { TrendingUp, BarChart3, Eye, Heart, MessageCircle, Plus, PieChart } from 'lucide-react';
import { contentOptimizerAPI } from '../services/api';
import StatCard from '../components/StatCard';
import StatusBadge from '../components/StatusBadge';
import EmptyState from '../components/EmptyState';
import LineChart from '../components/charts/LineChart';
import { PageHeading } from '../editorial/Workspace';
import type { ContentCampaign, ContentMetrics } from '../types';

export default function ContentOptimizerPage() {
  const [campaigns, setCampaigns] = useState<ContentCampaign[]>([]);
  const [metrics, setMetrics] = useState<ContentMetrics[]>([]);
  const [stats, setStats] = useState({ total_campaigns: 0, active_campaigns: 0, avg_engagement_rate: 0, total_views: 0 });
  const [filter, setFilter] = useState<'all' | 'active' | 'paused' | 'completed'>('all');
  const [showNewCampaign, setShowNewCampaign] = useState(false);
  const [newCampaign, setNewCampaign] = useState({ name: '', platform: 'wechat', budget: 0, startDate: '' });

  useEffect(() => {
    Promise.all([
      contentOptimizerAPI.getCampaigns().catch(() => []),
      contentOptimizerAPI.getMetrics().catch(() => []),
      contentOptimizerAPI.getStats().catch(() => ({ total_campaigns: 0, active_campaigns: 0, avg_engagement_rate: 0, total_views: 0 })),
    ]).then(([c, m, s]) => {
      setCampaigns(c);
      setMetrics(m);
      setStats(s);
    });
  }, []);

  const handleAddCampaign = () => {
    if (!newCampaign.name.trim()) return;
    contentOptimizerAPI.createCampaign(
      newCampaign.name,
      newCampaign.platform,
      newCampaign.budget,
      newCampaign.startDate || new Date().toISOString()
    ).then(() => {
      setNewCampaign({ name: '', platform: 'wechat', budget: 0, startDate: '' });
      setShowNewCampaign(false);
      contentOptimizerAPI.getCampaigns().then(setCampaigns);
    }).catch(() => setShowNewCampaign(false));
  };

  const handlePauseCampaign = (id: string) => {
    contentOptimizerAPI.pauseCampaign(id).then(() => {
      contentOptimizerAPI.getCampaigns().then(setCampaigns);
    });
  };

  const handleResumeCampaign = (id: string) => {
    contentOptimizerAPI.resumeCampaign(id).then(() => {
      contentOptimizerAPI.getCampaigns().then(setCampaigns);
    });
  };

  const filteredCampaigns = campaigns
    .filter(c => filter === 'all' || c.status === filter);


  return (
    <div className="space-y-4">
      <PageHeading title="内容优化" description="跟踪内容活动状态、互动率和阅读量。" />
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <StatCard title="活动总数" value={stats.total_campaigns} icon={BarChart3} color="text-medical-600" bgColor="bg-medical-50" />
        <StatCard title="进行中" value={stats.active_campaigns} icon={TrendingUp} color="text-health-600" bgColor="bg-health-50" />
        <StatCard title="平均互动率" value={`${stats.avg_engagement_rate.toFixed(2)}%`} icon={PieChart} color="text-warning-600" bgColor="bg-warning-50" />
        <StatCard title="总阅读量" value={stats.total_views} icon={Eye} color="text-medical-600" bgColor="bg-medical-50" />
      </div>

      <div className="page-toolbar">
        <div className="flex items-center gap-2">
          <button onClick={() => setFilter('all')} className={`px-3 py-1.5 text-xs font-medium rounded-lg transition-colors ${filter === 'all' ? 'bg-brand-600 text-white' : 'bg-slate-100 text-slate-500 hover:bg-slate-200'}`}>
            全部
          </button>
          <button onClick={() => setFilter('active')} className={`px-3 py-1.5 text-xs font-medium rounded-lg transition-colors ${filter === 'active' ? 'bg-brand-600 text-white' : 'bg-slate-100 text-slate-500 hover:bg-slate-200'}`}>
            进行中
          </button>
          <button onClick={() => setFilter('paused')} className={`px-3 py-1.5 text-xs font-medium rounded-lg transition-colors ${filter === 'paused' ? 'bg-brand-600 text-white' : 'bg-slate-100 text-slate-500 hover:bg-slate-200'}`}>
            已暂停
          </button>
          <button onClick={() => setFilter('completed')} className={`px-3 py-1.5 text-xs font-medium rounded-lg transition-colors ${filter === 'completed' ? 'bg-brand-600 text-white' : 'bg-slate-100 text-slate-500 hover:bg-slate-200'}`}>
            已完成
          </button>
        </div>
        <button onClick={() => setShowNewCampaign(!showNewCampaign)} className="flex items-center gap-1 px-3 py-1.5 bg-health-50 text-health-600 text-xs font-medium rounded-lg hover:bg-health-500/20 transition-colors">
          <Plus size={14} /> 创建活动
        </button>
      </div>

      {showNewCampaign && (
        <div className="animate-fadeIn flex flex-wrap gap-2 p-4 bg-slate-50 rounded-lg">
          <input type="text" value={newCampaign.name} onChange={(e) => setNewCampaign({ ...newCampaign, name: e.target.value })} placeholder="活动名称" className="flex-1 px-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-medical-500/30" />
          <select value={newCampaign.platform} onChange={(e) => setNewCampaign({ ...newCampaign, platform: e.target.value })} className="px-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-medical-500/30 bg-transparent">
            <option value="wechat">微信</option>
            <option value="douyin">抖音</option>
            <option value="xiaohongshu">小红书</option>
            <option value="bilibili">B站</option>
          </select>
          <input type="date" value={newCampaign.startDate} onChange={(e) => setNewCampaign({ ...newCampaign, startDate: e.target.value })} className="px-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-medical-500/30 bg-transparent" />
          <button onClick={handleAddCampaign} className="px-4 py-2 bg-brand-500 text-white text-sm font-medium rounded-lg hover:bg-brand-600 transition-colors">创建</button>
        </div>
      )}

      {filteredCampaigns.length === 0 ? (
        <EmptyState title="暂无内容活动" description="创建活动开始追踪医药内容效果" actionLabel="创建活动" onAction={() => setShowNewCampaign(true)} />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {filteredCampaigns.map((campaign) => (
            <div
              key={campaign.id}
              className="animate-fadeIn p-4 border border-slate-200 rounded-lg hover:border-medical-500/30 transition-colors"
            >
              <div className="flex items-start justify-between mb-3">
                <div>
                  <h3 className="text-sm font-semibold text-slate-900">{campaign.name}</h3>
                  <div className="flex items-center gap-2 mt-1">
                    <span className="text-xs text-slate-400">{campaign.platform}</span>
                    <span className="text-xs text-slate-400">·</span>
                    <span className="text-xs text-slate-400">预算 ¥{campaign.budget}</span>
                  </div>
                </div>
                <StatusBadge status={campaign.status} />
              </div>

              <div className="flex items-center justify-between mt-4">
                <div className="flex items-center gap-4 text-xs text-slate-500">
                  <span className="flex items-center gap-1"><Eye size={12} /> 阅读</span>
                  <span className="flex items-center gap-1"><Heart size={12} /> 点赞</span>
                  <span className="flex items-center gap-1"><MessageCircle size={12} /> 评论</span>
                </div>
                <div className="flex gap-2">
                  {campaign.status === 'active' && (
                    <button onClick={() => handlePauseCampaign(campaign.id)} className="px-2 py-1 text-xs bg-warning-50 text-warning-600 rounded hover:bg-warning-500/20 transition-colors">
                      暂停
                    </button>
                  )}
                  {campaign.status === 'paused' && (
                    <button onClick={() => handleResumeCampaign(campaign.id)} className="px-2 py-1 text-xs bg-health-50 text-health-600 rounded hover:bg-health-500/20 transition-colors">
                      恢复
                    </button>
                  )}
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      {metrics.length > 0 && (
        <div className="bg-white backdrop-blur rounded-xl border border-slate-200 p-4">
          <h3 className="text-sm font-semibold text-slate-800 mb-3 flex items-center gap-2">
            <TrendingUp size={16} className="text-medical-600" />
            内容互动趋势
          </h3>
          <LineChart
            data={metrics.slice(-10).map((m, i) => ({
              name: `D${i + 1}`,
              阅读: m.views,
              点赞: m.likes,
              评论: m.comments,
            }))}
            lines={[
              { key: '阅读', color: '#6366f1', name: '阅读' },
              { key: '点赞', color: '#10b981', name: '点赞' },
              { key: '评论', color: '#f59e0b', name: '评论' },
            ]}
            height={250}
          />
        </div>
      )}
    </div>
  );
}
