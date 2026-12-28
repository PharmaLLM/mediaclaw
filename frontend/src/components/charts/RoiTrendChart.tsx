import type { FC } from 'react';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from 'recharts';
import { TrendingUp } from 'lucide-react';
import { CHANNEL_COLORS, CHANNEL_LABELS } from '../../constants/channels';

interface TrendData {
  date: string;
  total_conversions?: number;
  total_revenue?: number;
  attribution_share?: number;
  revenue?: number;
  roi?: number;
}

interface RoiTrendChartProps {
  data?: Record<string, TrendData[]>;
  loading?: boolean;
  title?: string;
}

const FALLBACK_COLORS = ['#1a6df0', '#006bcb', '#019f64', '#d97706', '#dc2626'];

const RoiTrendChart: FC<RoiTrendChartProps> = ({ data = {}, loading = false, title = 'ROI 趋势' }) => {
  const channels = Object.keys(data);
  const merged: Record<string, { date: string; [channel: string]: string | number }> = {};
  for (const channel of channels) {
    for (const item of data[channel]) {
      const row = merged[item.date] ??= { date: item.date };
      row[channel] = item.total_revenue ?? item.revenue ?? 0;
    }
  }
  const chartData = Object.values(merged).sort((a, b) => a.date.localeCompare(b.date));

  if (loading) {
    return (
      <div className="bg-white rounded-xl border border-slate-200 p-5">
        <h3 className="text-lg font-semibold text-slate-900 mb-4">{title}</h3>
        <div className="animate-pulse h-64 bg-slate-100 rounded-xl"></div>
      </div>
    );
  }

  if (!channels.length || !chartData.length) {
    return (
      <div className="bg-white rounded-xl border border-slate-200 p-5">
        <h3 className="text-lg font-semibold text-slate-900 mb-4">{title}</h3>
        <div className="text-center py-12">
          <TrendingUp size={48} className="mx-auto text-slate-300 mb-3" />
          <p className="text-slate-400 text-sm">暂无趋势数据</p>
          <p className="text-slate-300 text-xs mt-1">积累数据后将自动生成 ROI 趋势</p>
        </div>
      </div>
    );
  }

  return (
    <div className="bg-white rounded-xl border border-slate-200 p-5">
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-lg font-semibold text-slate-900">{title}</h3>
        <span className="text-xs text-slate-400 bg-slate-100 px-2 py-1 rounded-full">
          {chartData.length} 个数据点
        </span>
      </div>
      <ResponsiveContainer width="100%" height={320}>
        <LineChart data={chartData}>
          <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
          <XAxis dataKey="date" tick={{ fontSize: 11, fill: '#94a3b8' }} />
          <YAxis tick={{ fontSize: 11, fill: '#94a3b8' }} />
          <Tooltip
            contentStyle={{ backgroundColor: '#171717', border: '1px solid #404040', borderRadius: '8px', color: '#e5e5e5' }}
            formatter={(value) => [`¥${Number(value).toFixed(2)}`, '收入']}
            labelStyle={{ fontWeight: 600, color: '#e5e5e5' }}
          />
          <Legend wrapperStyle={{ fontSize: '12px' }} formatter={(value) => CHANNEL_LABELS[value] || value} />
          {channels.map((channel, index) => (
            <Line
              key={channel}
              type="monotone"
              dataKey={channel}
              name={channel}
              stroke={CHANNEL_COLORS[channel]?.bg || FALLBACK_COLORS[index % FALLBACK_COLORS.length]}
              strokeWidth={2.5}
              dot={false}
              activeDot={{ r: 5, strokeWidth: 2, stroke: '#fff' }}
            />
          ))}
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
};

export default RoiTrendChart;
