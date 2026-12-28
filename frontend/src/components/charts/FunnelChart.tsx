import type { FC } from 'react';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Cell } from 'recharts';
import { Target, ArrowRight } from 'lucide-react';

interface FunnelStage {
  stage: string;
  type: string;
  count: number;
  conversion_rate: number;
  overall_rate: number;
}

interface FunnelChartProps {
  data?: FunnelStage[];
  loading?: boolean;
  title?: string;
}

const COLORS = ['#1a6df0', '#006bcb', '#019f64', '#d97706', '#dc2626'];

const FunnelChart: FC<FunnelChartProps> = ({ data = [], loading = false, title = '营销漏斗' }) => {
  if (loading) {
    return (
      <div className="bg-white rounded-xl border border-slate-200 p-5">
        <h3 className="text-lg font-semibold text-slate-900 mb-4">{title}</h3>
        <div className="space-y-4 animate-pulse">
          {[1, 2, 3, 4, 5].map(i => (
            <div key={i} className="h-10 bg-slate-200 rounded-lg"></div>
          ))}
        </div>
      </div>
    );
  }

  if (!data.length) {
    return (
      <div className="bg-white rounded-xl border border-slate-200 p-5">
        <h3 className="text-lg font-semibold text-slate-900 mb-4">{title}</h3>
        <div className="text-center py-12">
          <Target size={48} className="mx-auto text-slate-300 mb-3" />
          <p className="text-slate-400 text-sm">暂无漏斗数据</p>
          <p className="text-slate-300 text-xs mt-1">系统将自动记录患者触点并生成漏斗</p>
        </div>
      </div>
    );
  }

  return (
    <div className="bg-white rounded-xl border border-slate-200 p-5">
      <div className="flex items-center justify-between mb-5">
        <h3 className="text-lg font-semibold text-slate-900">{title}</h3>
        <span className="text-xs text-slate-400 bg-slate-100 px-2 py-1 rounded-full">
          {data.length} 个阶段
        </span>
      </div>
      <div className="space-y-3">
        {data.map((stage, index) => (
          <div key={stage.type} className="group">
            <div className="flex items-center gap-3">
              <div className="w-20 text-sm font-medium text-slate-700">{stage.stage}</div>
              <div className="flex-1 relative">
                <div
                  className="h-10 rounded-lg flex items-center justify-end pr-3 transition-all duration-500 group-hover:opacity-90"
                  style={{
                    width: `${Math.max(15, stage.overall_rate)}%`,
                    backgroundColor: COLORS[index % COLORS.length],
                  }}
                >
                  <span className="text-white text-sm font-semibold drop-shadow">{stage.count.toLocaleString()}</span>
                </div>
              </div>
              <div className="w-16 text-right text-sm font-medium text-slate-600">
                {stage.conversion_rate > 0 ? `${stage.conversion_rate}%` : '-'}
              </div>
            </div>
            {index < data.length - 1 && (
              <div className="flex items-center justify-center py-1 ml-20">
                <ArrowRight size={12} className="text-slate-300 rotate-90" />
              </div>
            )}
          </div>
        ))}
      </div>
      <div className="mt-6 pt-4 border-t border-slate-100">
        <h4 className="text-sm font-medium text-slate-700 mb-3">阶段转化率</h4>
        <ResponsiveContainer width="100%" height={180}>
          <BarChart data={data}>
            <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
            <XAxis dataKey="stage" tick={{ fontSize: 12, fill: '#94a3b8' }} />
            <YAxis tick={{ fontSize: 12, fill: '#94a3b8' }} />
            <Tooltip
              contentStyle={{ backgroundColor: '#171717', border: '1px solid #404040', borderRadius: '8px', color: '#e5e5e5' }}
              formatter={(value) => `${value}%`}
              labelStyle={{ fontWeight: 600, color: '#e5e5e5' }}
            />
            <Bar dataKey="conversion_rate" radius={[4, 4, 0, 0]} maxBarSize={60}>
              {data.map((_, index) => (
                <Cell key={index} fill={COLORS[index % COLORS.length]} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
};

export default FunnelChart;
