import type { FC } from 'react';
import { RadarChart, PolarGrid, PolarAngleAxis, PolarRadiusAxis, Radar, Legend, ResponsiveContainer } from 'recharts';
import { GitMerge } from 'lucide-react';

interface ChannelData {
  channel: string;
  total_conversions: number;
  total_revenue: number;
  unique_patients: number;
  total_touchpoints: number;
  revenue_share?: number;
}

interface ChannelRadarProps {
  data?: ChannelData[];
  loading?: boolean;
  title?: string;
}

const ChannelRadar: FC<ChannelRadarProps> = ({ data = [], loading = false, title = '渠道对比' }) => {
  if (loading) {
    return (
      <div className="bg-white rounded-xl border border-slate-200 p-5">
        <h3 className="text-lg font-semibold text-slate-900 mb-4">{title}</h3>
        <div className="animate-pulse h-72 bg-slate-100 rounded-xl"></div>
      </div>
    );
  }

  if (!data.length) {
    return (
      <div className="bg-white rounded-xl border border-slate-200 p-5">
        <h3 className="text-lg font-semibold text-slate-900 mb-4">{title}</h3>
        <div className="text-center py-12">
          <GitMerge size={48} className="mx-auto text-slate-300 mb-3" />
          <p className="text-slate-400 text-sm">暂无渠道对比数据</p>
        </div>
      </div>
    );
  }

  const maxConversions = Math.max(...data.map(d => d.total_conversions), 1);
  const maxRevenue = Math.max(...data.map(d => d.total_revenue), 1);
  const maxPatients = Math.max(...data.map(d => d.unique_patients), 1);
  const maxTouchpoints = Math.max(...data.map(d => d.total_touchpoints), 1);

  const radarData = data.map(d => ({
    channel: d.channel,
    conversions: Math.round((d.total_conversions / maxConversions) * 100),
    revenue: Math.round((d.total_revenue / maxRevenue) * 100),
    patients: Math.round((d.unique_patients / maxPatients) * 100),
    touchpoints: Math.round((d.total_touchpoints / maxTouchpoints) * 100),
  }));

  return (
    <div className="bg-white rounded-xl border border-slate-200 p-5">
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-lg font-semibold text-slate-900">{title}</h3>
        <span className="text-xs text-slate-400 bg-slate-100 px-2 py-1 rounded-full">
          {data.length} 个渠道
        </span>
      </div>
      <ResponsiveContainer width="100%" height={380}>
        <RadarChart data={radarData}>
          <PolarGrid stroke="#e2e8f0" />
          <PolarAngleAxis dataKey="channel" tick={{ fill: '#64748b', fontSize: 12 }} />
          <PolarRadiusAxis angle={30} domain={[0, 100]} tick={false} axisLine={false} />
          <Radar name="转化数" dataKey="conversions" stroke="#1a6df0" fill="#1a6df0" fillOpacity={0.2} strokeWidth={2} />
          <Radar name="收入" dataKey="revenue" stroke="#019f64" fill="#019f64" fillOpacity={0.2} strokeWidth={2} />
          <Radar name="患者数" dataKey="patients" stroke="#d97706" fill="#d97706" fillOpacity={0.2} strokeWidth={2} />
          <Radar name="触点" dataKey="touchpoints" stroke="#dc2626" fill="#dc2626" fillOpacity={0.2} strokeWidth={2} />
          <Legend wrapperStyle={{ fontSize: '12px' }} />
        </RadarChart>
      </ResponsiveContainer>
    </div>
  );
};

export default ChannelRadar;
