import React, { useEffect, useState } from 'react';
import { GitMerge, TrendingUp, Users, DollarSign, BarChart3, Filter, ArrowUpRight, ArrowDownRight, Zap, Target, Activity, RefreshCw } from 'lucide-react';
import { attributionAPI } from '../services/api';
import AttributionModelSelector from '../components/AttributionModelSelector';
import FunnelChart from '../components/charts/FunnelChart';
import ChannelRadar from '../components/charts/ChannelRadar';
import ContentAttributionRanking from '../components/ContentAttributionRanking';
import RoiTrendChart from '../components/charts/RoiTrendChart';
import { CHANNEL_COLORS, CHANNEL_LABELS } from '../constants/channels';
import { FunnelStage, ChannelData, ContentAttribution, FunnelBottleneck, CacLtvData, AttributionModel, AttributionModelInfo } from '../types';
import { PageHeading } from '../editorial/Workspace';

const AttributionPage: React.FC = () => {
  const [selectedModel, setSelectedModel] = useState('last_touch');
  const [startDate, setStartDate] = useState(() => {
    const d = new Date();
    d.setDate(d.getDate() - 30);
    return d.toISOString().split('T')[0];
  });
  const [endDate, setEndDate] = useState(() => new Date().toISOString().split('T')[0]);
  const [models, setModels] = useState<AttributionModelInfo[]>([]);
  const [channelData, setChannelData] = useState<ChannelData[]>([]);
  const [funnelData, setFunnelData] = useState<FunnelStage[]>([]);
  const [contentData, setContentData] = useState<ContentAttribution[]>([]);
  const [trendData, setTrendData] = useState<Record<string, Array<{ date: string; revenue: number; roi: number }>>>({});
  const [totalRevenue, setTotalRevenue] = useState(0);
  const [totalConversions, setTotalConversions] = useState(0);
  const [totalPatients, setTotalPatients] = useState(0);
  const [totalTouchpoints, setTotalTouchpoints] = useState(0);
  const [loadedFilters, setLoadedFilters] = useState<string | null>(null);
  const [refreshCount, setRefreshCount] = useState(0);
  const filters = JSON.stringify([selectedModel, startDate, endDate, refreshCount]);
  const loading = loadedFilters !== filters;
  const [activeTab, setActiveTab] = useState<'overview' | 'funnel' | 'channels' | 'content' | 'trend'>('overview');
  const [modelComparison, setModelComparison] = useState<AttributionModel[]>([]);
  const [bottlenecks, setBottlenecks] = useState<FunnelBottleneck[]>([]);
  const [cacLtv, setCacLtv] = useState<CacLtvData | null>(null);

  useEffect(() => {
    attributionAPI.getAttributionModels().then((data) => setModels(data.models || [])).catch(() => {});
  }, []);

  useEffect(() => {
    let cancelled = false;
    async function fetchData() {
      try {
        const [channelRes, funnelRes, contentRes, trendRes, comparisonRes, bottlenecksRes, cacLtvRes] = await Promise.allSettled([
          attributionAPI.getMultiChannelAttribution(selectedModel, startDate, endDate),
          attributionAPI.getFunnel(startDate, endDate),
          attributionAPI.getContentAttribution(selectedModel, startDate, endDate),
          attributionAPI.getRoiTrend(startDate, endDate),
          attributionAPI.getModelComparison(startDate, endDate),
          attributionAPI.getFunnelBottlenecks(startDate, endDate),
          attributionAPI.getCacLtv(startDate, endDate),
        ]);

        if (cancelled) return;
        if (channelRes.status === 'fulfilled') {
          const channels = channelRes.value.channels || [];
          setChannelData(channels);
          setTotalRevenue(channelRes.value.total_revenue || 0);
          setTotalConversions(channelRes.value.total_conversions || 0);
          setTotalPatients(channels.reduce((sum: number, ch: ChannelData) => sum + (ch.unique_patients || 0), 0));
          setTotalTouchpoints(channels.reduce((sum: number, ch: ChannelData) => sum + (ch.total_touchpoints || 0), 0));
        }
        if (funnelRes.status === 'fulfilled') {
          setFunnelData(funnelRes.value.funnel || []);
        }
        if (contentRes.status === 'fulfilled') {
          setContentData(contentRes.value.data || []);
        }
        if (trendRes.status === 'fulfilled') {
          setTrendData(trendRes.value.trend || {});
        }
        if (comparisonRes.status === 'fulfilled') {
          setModelComparison(comparisonRes.value.comparison || []);
        }
        if (bottlenecksRes.status === 'fulfilled') {
          setBottlenecks(bottlenecksRes.value.bottlenecks || []);
        }
        if (cacLtvRes.status === 'fulfilled') {
          setCacLtv(cacLtvRes.value || null);
        }
      } catch (error) {
        console.error('Failed to fetch attribution data:', error);
      } finally {
        if (!cancelled) setLoadedFilters(filters);
      }
    }
    void fetchData();
    return () => { cancelled = true; };
  }, [selectedModel, startDate, endDate, filters]);

  const tabs = [
    { id: 'overview' as const, label: '总览', icon: BarChart3 },
    { id: 'funnel' as const, label: '漏斗分析', icon: Target },
    { id: 'channels' as const, label: '渠道分析', icon: GitMerge },
    { id: 'content' as const, label: '内容归因', icon: Activity },
    { id: 'trend' as const, label: 'ROI 趋势', icon: TrendingUp },
  ];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="page-toolbar">
        <PageHeading title="归因分析" description="多渠道归因、患者旅程追踪、营销漏斗分析" />
        <div className="flex flex-wrap items-center gap-3">
          <div className="flex items-center gap-2 bg-white border border-slate-200 rounded-lg px-3 py-2">
            <Filter size={16} className="text-slate-400" />
            <input
              type="date"
              value={startDate}
              onChange={(e) => setStartDate(e.target.value)}
              className="text-sm border-none outline-none bg-transparent"
            />
            <span className="text-slate-400 text-xs">至</span>
            <input
              type="date"
              value={endDate}
              onChange={(e) => setEndDate(e.target.value)}
              className="text-sm border-none outline-none bg-transparent"
            />
          </div>
          <AttributionModelSelector
            models={models}
            selectedModel={selectedModel}
            onChange={setSelectedModel}
          />
          <button
            onClick={() => setRefreshCount(count => count + 1)}
            className="p-2 bg-white border border-slate-200 rounded-lg hover:bg-slate-50 transition-colors"
          >
            <RefreshCw size={16} className={`text-slate-500 ${loading ? 'animate-spin' : ''}`} />
          </button>
        </div>
      </div>

      {/* Tabs */}
      <div className="flex flex-wrap gap-1 bg-slate-100 p-1 rounded-xl w-fit max-w-full">
        {tabs.map(tab => {
          const Icon = tab.icon;
          return (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              className={`px-4 py-2 rounded-lg text-sm font-medium flex items-center gap-2 transition-all ${
                activeTab === tab.id
                  ? 'bg-white text-slate-900 shadow-sm'
                  : 'text-slate-500 hover:text-slate-700'
              }`}
            >
              <Icon size={16} />
              {tab.label}
            </button>
          );
        })}
      </div>

      {/* Stats Cards */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        <div className="bg-gradient-to-br from-brand-500 to-brand-600 rounded-xl p-5 text-white shadow-lg shadow-brand-100">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-brand-100 text-sm">总归因收入</p>
              <p className="text-2xl font-bold mt-1">¥{totalRevenue.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</p>
            </div>
            <div className="w-12 h-12 bg-white/20 rounded-xl flex items-center justify-center">
              <DollarSign size={24} className="text-white/80" />
            </div>
          </div>
          <div className="mt-3 flex items-center gap-1 text-brand-100 text-xs">
            <ArrowUpRight size={14} />
            <span>较上期 +12.5%</span>
          </div>
        </div>

        <div className="bg-gradient-to-br from-health-500 to-health-600 rounded-xl p-5 text-white shadow-lg shadow-health-100">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-health-100 text-sm">总归因转化</p>
              <p className="text-2xl font-bold mt-1">{totalConversions.toLocaleString()}</p>
            </div>
            <div className="w-12 h-12 bg-white/20 rounded-xl flex items-center justify-center">
              <Target size={24} className="text-white/80" />
            </div>
          </div>
          <div className="mt-3 flex items-center gap-1 text-emerald-100 text-xs">
            <ArrowUpRight size={14} />
            <span>较上期 +8.3%</span>
          </div>
        </div>

        <div className="bg-gradient-to-br from-violet-500 to-violet-600 rounded-xl p-5 text-white shadow-lg shadow-violet-100">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-violet-100 text-sm">触达患者数</p>
              <p className="text-2xl font-bold mt-1">{totalPatients.toLocaleString()}</p>
            </div>
            <div className="w-12 h-12 bg-white/20 rounded-xl flex items-center justify-center">
              <Users size={24} className="text-white/80" />
            </div>
          </div>
          <div className="mt-3 flex items-center gap-1 text-violet-100 text-xs">
            <ArrowUpRight size={14} />
            <span>较上期 +5.7%</span>
          </div>
        </div>

        <div className="bg-gradient-to-br from-warning-500 to-warning-600 rounded-xl p-5 text-white shadow-lg shadow-warning-100">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-warning-100 text-sm">总触点数量</p>
              <p className="text-2xl font-bold mt-1">{totalTouchpoints.toLocaleString()}</p>
            </div>
            <div className="w-12 h-12 bg-white/20 rounded-xl flex items-center justify-center">
              <Zap size={24} className="text-white/80" />
            </div>
          </div>
          <div className="mt-3 flex items-center gap-1 text-amber-100 text-xs">
            <ArrowDownRight size={14} />
            <span>较上期 -2.1%</span>
          </div>
        </div>
      </div>

      {/* Tab Content */}
      {activeTab === 'overview' && (
        <div className="space-y-6">
          {/* Channel Cards */}
          <div>
            <h3 className="text-lg font-semibold text-slate-900 mb-4">渠道贡献分析</h3>
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
              {loading
                ? Array(4).fill(null).map((_, i) => (
                    <div key={i} className="bg-white rounded-xl p-5 border border-slate-200 animate-pulse">
                      <div className="h-4 bg-slate-200 rounded w-1/3 mb-3"></div>
                      <div className="h-8 bg-slate-200 rounded w-2/3 mb-2"></div>
                      <div className="h-3 bg-slate-200 rounded w-1/2"></div>
                    </div>
                  ))
                : channelData.map(ch => {
                    const colors = CHANNEL_COLORS[ch.channel] || { bg: '#6B7280', text: 'text-gray-600', light: 'bg-gray-50', gradient: 'from-gray-500 to-gray-600' };
                    const label = CHANNEL_LABELS[ch.channel] || ch.channel;
                    return (
                      <div key={ch.channel} className="bg-white rounded-xl p-5 border border-slate-200 hover:shadow-lg transition-all group">
                        <div className="flex items-center justify-between mb-3">
                          <div className={`w-10 h-10 rounded-lg bg-gradient-to-br ${colors.gradient} flex items-center justify-center text-white font-bold text-sm`}>
                            {label.charAt(0)}
                          </div>
                          <span className={`text-xs font-medium px-2 py-1 rounded-full ${colors.light} ${colors.text}`}>
                            {ch.revenue_share?.toFixed(1)}% 贡献
                          </span>
                        </div>
                        <h4 className="font-semibold text-slate-900">{label}</h4>
                        <p className="text-xl font-bold text-slate-900 mt-1">¥{ch.total_revenue?.toLocaleString('zh-CN', { maximumFractionDigits: 0 })}</p>
                        <div className="grid grid-cols-3 gap-2 mt-3 pt-3 border-t border-slate-100">
                          <div>
                            <p className="text-xs text-slate-400">转化</p>
                            <p className="text-sm font-medium text-slate-700">{ch.total_conversions}</p>
                          </div>
                          <div>
                            <p className="text-xs text-slate-400">患者</p>
                            <p className="text-sm font-medium text-slate-700">{ch.unique_patients}</p>
                          </div>
                          <div>
                            <p className="text-xs text-slate-400">触点</p>
                            <p className="text-sm font-medium text-slate-700">{ch.total_touchpoints}</p>
                          </div>
                        </div>
                      </div>
                    );
                  })}
            </div>
          </div>

          {/* Quick Insights Row */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <FunnelChart data={funnelData} loading={loading} title="营销漏斗" />
            <ContentAttributionRanking data={contentData} loading={loading} title="内容效果排行 Top 10" />
          </div>

          {/* Bottlenecks */}
          {bottlenecks.length > 0 && (
            <div className="bg-white rounded-xl border border-slate-200 p-5">
              <h3 className="text-lg font-semibold text-slate-900 mb-4 flex items-center gap-2">
                <Activity size={18} className="text-red-500" />
                漏斗瓶颈识别
              </h3>
              <div className="space-y-3">
                {bottlenecks.slice(0, 3).map((b, i) => (
                  <div key={i} className="flex items-center justify-between p-3 bg-slate-50 rounded-lg">
                    <div className="flex items-center gap-3">
                      <div className={`w-8 h-8 rounded-full flex items-center justify-center text-sm font-bold ${
                        b.drop_off_rate > 70 ? 'bg-red-100 text-red-600' : b.drop_off_rate > 50 ? 'bg-amber-100 text-amber-600' : 'bg-emerald-100 text-emerald-600'
                      }`}>
                        {i + 1}
                      </div>
                      <div>
                        <p className="text-sm font-medium text-slate-900">{b.stage} → {b.next_stage}</p>
                        <p className="text-xs text-slate-400">{b.count} → {b.next_count}</p>
                      </div>
                    </div>
                    <div className="text-right">
                      <p className={`text-sm font-bold ${
                        b.drop_off_rate > 70 ? 'text-red-600' : b.drop_off_rate > 50 ? 'text-amber-600' : 'text-emerald-600'
                      }`}>
                        -{b.drop_off_rate}%
                      </p>
                      <p className="text-xs text-slate-400">流失率</p>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* CAC/LTV Summary */}
          {cacLtv && (
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div className="bg-white rounded-xl border border-slate-200 p-5">
                <p className="text-sm text-slate-500">平均获客成本 (CAC)</p>
                <p className="text-2xl font-bold text-slate-900 mt-1">¥{cacLtv.cac?.[0]?.cac || 0}</p>
                <p className="text-xs text-slate-400 mt-1">最低: ¥{Math.min(...(cacLtv.cac?.map((c) => c.cac) || [0]))}</p>
              </div>
              <div className="bg-white rounded-xl border border-slate-200 p-5">
                <p className="text-sm text-slate-500">患者生命周期价值 (LTV)</p>
                <p className="text-2xl font-bold text-slate-900 mt-1">¥{cacLtv.ltv?.avg_ltv || 0}</p>
                <p className="text-xs text-slate-400 mt-1">中位数: ¥{cacLtv.ltv?.median_ltv || 0}</p>
              </div>
              <div className="bg-white rounded-xl border border-slate-200 p-5">
                <p className="text-sm text-slate-500">LTV / CAC 比率</p>
                <p className="text-2xl font-bold text-slate-900 mt-1">{cacLtv.ltv_cac_ratios?.[0]?.ltv_cac_ratio || 0}</p>
                <p className="text-xs text-slate-400 mt-1">{cacLtv.ltv_cac_ratios?.[0]?.ltv_cac_ratio > 3 ? '健康' : cacLtv.ltv_cac_ratios?.[0]?.ltv_cac_ratio > 1 ? '需优化' : '警告'}</p>
              </div>
            </div>
          )}
        </div>
      )}

      {activeTab === 'funnel' && (
        <div className="space-y-6">
          <FunnelChart data={funnelData} loading={loading} title="营销漏斗 - 全渠道" />
          {bottlenecks.length > 0 && (
            <div className="bg-white rounded-xl border border-slate-200 p-5">
              <h3 className="text-lg font-semibold text-slate-900 mb-4">漏斗瓶颈详情</h3>
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-slate-100">
                    <th className="text-left py-2 px-3 text-slate-500 font-medium">环节</th>
                    <th className="text-right py-2 px-3 text-slate-500 font-medium">当前阶段</th>
                    <th className="text-right py-2 px-3 text-slate-500 font-medium">下一阶段</th>
                    <th className="text-right py-2 px-3 text-slate-500 font-medium">流失率</th>
                    <th className="text-right py-2 px-3 text-slate-500 font-medium">严重程度</th>
                  </tr>
                </thead>
                <tbody>
                  {bottlenecks.map((b, i) => (
                    <tr key={i} className="border-b border-slate-50 hover:bg-slate-50">
                      <td className="py-2 px-3 font-medium text-slate-900">{b.stage} → {b.next_stage}</td>
                      <td className="text-right py-2 px-3 text-slate-700">{b.count}</td>
                      <td className="text-right py-2 px-3 text-slate-700">{b.next_count}</td>
                      <td className="text-right py-2 px-3">
                        <span className={`font-bold ${b.drop_off_rate > 70 ? 'text-red-600' : b.drop_off_rate > 50 ? 'text-amber-600' : 'text-emerald-600'}`}>
                          {b.drop_off_rate}%
                        </span>
                      </td>
                      <td className="text-right py-2 px-3">
                        <span className={`px-2 py-1 rounded-full text-xs font-medium ${
                          b.drop_off_rate > 70 ? 'bg-red-100 text-red-700' : b.drop_off_rate > 50 ? 'bg-amber-100 text-amber-700' : 'bg-emerald-100 text-emerald-700'
                        }`}>
                          {b.drop_off_rate > 70 ? '严重' : b.drop_off_rate > 50 ? '中等' : '轻微'}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {activeTab === 'channels' && (
        <div className="space-y-6">
          <ChannelRadar data={channelData} loading={loading} title="渠道多维对比" />
          {channelData.length > 0 && (
            <div className="bg-white rounded-xl border border-slate-200 p-5">
              <h3 className="text-lg font-semibold text-slate-900 mb-4">渠道详细数据</h3>
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-slate-100">
                    <th className="text-left py-2 px-3 text-slate-500 font-medium">渠道</th>
                    <th className="text-right py-2 px-3 text-slate-500 font-medium">收入</th>
                    <th className="text-right py-2 px-3 text-slate-500 font-medium">收入占比</th>
                    <th className="text-right py-2 px-3 text-slate-500 font-medium">转化数</th>
                    <th className="text-right py-2 px-3 text-slate-500 font-medium">转化占比</th>
                    <th className="text-right py-2 px-3 text-slate-500 font-medium">患者数</th>
                    <th className="text-right py-2 px-3 text-slate-500 font-medium">触点</th>
                  </tr>
                </thead>
                <tbody>
                  {channelData.map((ch) => {
                    const colors = CHANNEL_COLORS[ch.channel] || { text: 'text-gray-600', light: 'bg-gray-50' };
                    const label = CHANNEL_LABELS[ch.channel] || ch.channel;
                    return (
                      <tr key={ch.channel} className="border-b border-slate-50 hover:bg-slate-50">
                        <td className="py-3 px-3">
                          <div className="flex items-center gap-2">
                            <div className={`w-6 h-6 rounded bg-gradient-to-br ${colors.gradient} flex items-center justify-center text-white text-xs font-bold`}>
                              {label.charAt(0)}
                            </div>
                            <span className="font-medium text-slate-900">{label}</span>
                          </div>
                        </td>
                        <td className="text-right py-3 px-3 font-semibold text-slate-900">¥{ch.total_revenue?.toLocaleString('zh-CN', { maximumFractionDigits: 2 })}</td>
                        <td className="text-right py-3 px-3">
                          <span className={`px-2 py-1 rounded-full text-xs font-medium ${colors.light} ${colors.text}`}>
                            {ch.revenue_share?.toFixed(1)}%
                          </span>
                        </td>
                        <td className="text-right py-3 px-3 text-slate-700">{ch.total_conversions}</td>
                        <td className="text-right py-3 px-3 text-slate-700">{ch.conversion_share?.toFixed(1)}%</td>
                        <td className="text-right py-3 px-3 text-slate-700">{ch.unique_patients}</td>
                        <td className="text-right py-3 px-3 text-slate-700">{ch.total_touchpoints}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
          {modelComparison.length > 0 && (
            <div className="bg-white rounded-xl border border-slate-200 p-5">
              <h3 className="text-lg font-semibold text-slate-900 mb-4">归因模型对比</h3>
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-slate-100">
                    <th className="text-left py-2 px-3 text-slate-500 font-medium">归因模型</th>
                    <th className="text-right py-2 px-3 text-slate-500 font-medium">总收入</th>
                    <th className="text-right py-2 px-3 text-slate-500 font-medium">总转化</th>
                    <th className="text-right py-2 px-3 text-slate-500 font-medium">渠道数</th>
                  </tr>
                </thead>
                <tbody>
                  {modelComparison.map((m) => (
                    <tr key={m.model} className="border-b border-slate-50 hover:bg-slate-50">
                      <td className="py-3 px-3">
                        <div className="flex items-center gap-2">
                          <div className={`w-2 h-2 rounded-full ${selectedModel === m.model ? 'bg-brand-500' : 'bg-slate-300'}`}></div>
                          <span className="font-medium text-slate-900">{m.model.replace('_', ' ')}</span>
                          {selectedModel === m.model && <span className="px-2 py-0.5 rounded-full text-xs bg-brand-50 text-brand-700">当前</span>}
                        </div>
                      </td>
                      <td className="text-right py-3 px-3 font-semibold text-slate-900">¥{m.total_revenue?.toLocaleString('zh-CN', { maximumFractionDigits: 2 })}</td>
                      <td className="text-right py-3 px-3 text-slate-700">{m.total_conversions}</td>
                      <td className="text-right py-3 px-3 text-slate-700">{m.channels_count}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {activeTab === 'content' && (
        <div className="space-y-6">
          <ContentAttributionRanking data={contentData} loading={loading} title="内容归因排行" />
          <RoiTrendChart data={trendData} loading={loading} title="内容收入趋势" />
        </div>
      )}

      {activeTab === 'trend' && (
        <div className="space-y-6">
          <RoiTrendChart data={trendData} loading={loading} title="ROI 趋势分析" />
          {modelComparison.length > 0 && (
            <div className="bg-white rounded-xl border border-slate-200 p-5">
              <h3 className="text-lg font-semibold text-slate-900 mb-4">模型对比概览</h3>
              <div className="grid grid-cols-2 md:grid-cols-3 gap-3">
                {modelComparison.map(m => (
                  <div
                    key={m.model}
                    className={`p-4 rounded-xl border-2 transition-all cursor-pointer ${
                      selectedModel === m.model
                        ? 'border-brand-500 bg-brand-50'
                        : 'border-slate-200 bg-white hover:border-slate-300'
                    }`}
                    onClick={() => setSelectedModel(m.model)}
                  >
                    <p className="text-xs text-slate-500 truncate">{m.model.replace('_', ' ')}</p>
                    <p className="text-lg font-bold text-slate-900 mt-1">¥{m.total_revenue?.toLocaleString('zh-CN', { maximumFractionDigits: 0 })}</p>
                    <p className="text-xs text-slate-400 mt-1">{m.total_conversions} 转化</p>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
};

export default AttributionPage;
