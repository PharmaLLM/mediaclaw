import React from 'react';

interface Touchpoint {
  id: number;
  patient_id: string;
  content_id: string | null;
  kol_id: string | null;
  channel: string | null;
  platform: string | null;
  touchpoint_type: string;
  timestamp: string;
  session_id: string | null;
  metadata: Record<string, unknown>;
}

interface Conversion {
  id: number;
  patient_id: string;
  conversion_type: string;
  value: number;
  timestamp: string;
}

interface TouchpointTimelineProps {
  journey?: Touchpoint[];
  conversions?: Conversion[];
  loading?: boolean;
}

const TOUCHPOINT_COLORS: Record<string, string> = {
  view: '#1a6df0',
  click: '#019f64',
  interact: '#d97706',
  inquire: '#006bcb',
  purchase: '#dc2626',
};

const TOUCHPOINT_LABELS: Record<string, string> = {
  view: '曝光',
  click: '点击',
  interact: '互动',
  inquire: '咨询',
  purchase: '购买',
};

const TouchpointTimeline: React.FC<TouchpointTimelineProps> = ({ journey = [], conversions = [], loading = false }) => {
  if (loading) {
    return (
      <div className="animate-pulse space-y-4 p-6">
        <div className="h-4 bg-slate-200 rounded w-1/4"></div>
        {[1, 2, 3].map(i => (
          <div key={i} className="h-12 bg-slate-200 rounded"></div>
        ))}
      </div>
    );
  }

  const allEvents = [
    ...journey.map(j => ({ ...j, event_type: 'touchpoint' as const })),
    ...conversions.map(c => ({ ...c, event_type: 'conversion' as const })),
  ].sort((a, b) => new Date(a.timestamp).getTime() - new Date(b.timestamp).getTime());

  if (!allEvents.length) {
    return <div className="text-center py-8 text-slate-500">暂无旅程数据</div>;
  }

  return (
    <div className="space-y-4">
      {allEvents.map((event, index) => {
        const isConversion = event.event_type === 'conversion';
        const tpType = isConversion ? '' : event.touchpoint_type;
        const color = isConversion ? '#dc2626' : (TOUCHPOINT_COLORS[tpType] || '#64748b');
        const label = isConversion ? event.conversion_type : (TOUCHPOINT_LABELS[tpType] || tpType);
        
        return (
          <div key={index} className="flex items-start gap-4">
            <div className="flex flex-col items-center">
              <div className="w-4 h-4 rounded-full" style={{ backgroundColor: color }}></div>
              {index < allEvents.length - 1 && <div className="w-0.5 h-12 bg-slate-200"></div>}
            </div>
            <div className="flex-1 pb-8">
              <div className="bg-white rounded-lg p-4 shadow-sm border border-slate-100">
                <div className="flex items-center justify-between mb-2">
                  <span className="text-sm font-medium" style={{ color }}>{label}</span>
                  <span className="text-xs text-slate-400">
                    {new Date(event.timestamp).toLocaleString('zh-CN')}
                  </span>
                </div>
                <div className="text-sm text-slate-600 space-y-1">
                  {'content_id' in event && event.content_id && <div>内容 ID: {event.content_id}</div>}
                  {'channel' in event && event.channel && <div>渠道: {event.channel}</div>}
                  {'platform' in event && event.platform && <div>平台: {event.platform}</div>}
                  {isConversion && <div className="font-semibold text-health-600">价值: ¥{event.value.toFixed(2)}</div>}
                </div>
              </div>
            </div>
          </div>
        );
      })}
    </div>
  );
};

export default TouchpointTimeline;
