import React from 'react';
import { Video, ChevronRight } from 'lucide-react';
import { CHANNEL_COLORS, CHANNEL_LABELS } from '../constants/channels';
import type { ContentAttribution } from '../types';

interface ContentAttributionRankingProps {
  data?: ContentAttribution[];
  loading?: boolean;
  title?: string;
  limit?: number;
}

const ContentAttributionRanking: React.FC<ContentAttributionRankingProps> = ({
  data = [],
  loading = false,
  title = '内容效果排行',
  limit = 10,
}) => {
  const rankingData = [...data].sort((a, b) => b.total_revenue - a.total_revenue).slice(0, limit);
  const maxRevenue = Math.max(...rankingData.map(d => d.total_revenue), 1);

  if (loading) {
    return (
      <div className="bg-white rounded-xl border border-slate-200 p-5">
        <h3 className="text-lg font-semibold text-slate-900 mb-4">{title}</h3>
        <div className="animate-pulse space-y-3">
          {[1, 2, 3, 4, 5].map(i => (
            <div key={i} className="h-16 bg-slate-100 rounded-lg"></div>
          ))}
        </div>
      </div>
    );
  }

  if (!rankingData.length) {
    return (
      <div className="bg-white rounded-xl border border-slate-200 p-5">
        <h3 className="text-lg font-semibold text-slate-900 mb-4">{title}</h3>
        <div className="text-center py-12">
          <Video size={48} className="mx-auto text-slate-300 mb-3" />
          <p className="text-slate-400 text-sm">暂无内容排行数据</p>
          <p className="text-slate-300 text-xs mt-1">内容归因后将自动生成效能排行</p>
        </div>
      </div>
    );
  }

  return (
    <div className="bg-white rounded-xl border border-slate-200 p-5">
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-lg font-semibold text-slate-900">{title}</h3>
        <span className="text-xs text-slate-400 bg-slate-100 px-2 py-1 rounded-full">
          Top {Math.min(limit, rankingData.length)}
        </span>
      </div>
      <div className="space-y-2">
        {rankingData.map((item, index) => {
          const colors = CHANNEL_COLORS[item.channel] || { text: 'text-gray-600', light: 'bg-gray-50' };
          const channelLabel = CHANNEL_LABELS[item.channel] || item.channel;
          return (
            <div
              key={item.content_id}
              className="flex items-center gap-3 p-3 rounded-lg hover:bg-slate-50 transition-colors group"
            >
              <div className={`w-7 h-7 flex items-center justify-center rounded-full text-sm font-bold shrink-0 ${
                index === 0 ? 'bg-amber-100 text-amber-700' : index === 1 ? 'bg-slate-200 text-slate-600' : index === 2 ? 'bg-orange-100 text-orange-700' : 'bg-slate-100 text-slate-500'
              }`}>
                {index + 1}
              </div>
              <div className="flex-1 min-w-0">
                <div className="flex items-center justify-between mb-1.5">
                  <div className="flex items-center gap-2 min-w-0">
                    <span className={`px-2 py-0.5 rounded text-xs font-medium ${colors.light} ${colors.text}`}>
                      {channelLabel}
                    </span>
                    <span className="text-sm font-medium text-slate-900 truncate">{item.content_id}</span>
                  </div>
                  <span className="text-sm font-bold text-slate-900 ml-2">¥{item.total_revenue.toFixed(0)}</span>
                </div>
                <div className="w-full bg-slate-100 rounded-full h-1.5">
                  <div
                    className={`h-1.5 rounded-full bg-gradient-to-r ${colors.gradient} transition-all duration-500`}
                    style={{ width: `${(item.total_revenue / maxRevenue) * 100}%` }}
                  ></div>
                </div>
                <div className="flex items-center gap-4 mt-1">
                  <span className="text-xs text-slate-400">{item.total_conversions} 转化</span>
                  <span className="text-xs text-slate-400">{item.unique_patients} 患者</span>
                  <span className="text-xs text-slate-400">权重 {item.avg_weight?.toFixed(2)}</span>
                </div>
              </div>
              <ChevronRight size={16} className="text-slate-300 group-hover:text-slate-500 shrink-0 transition-colors" />
            </div>
          );
        })}
      </div>
    </div>
  );
};

export default ContentAttributionRanking;
