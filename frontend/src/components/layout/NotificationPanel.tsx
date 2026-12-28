import { useAppStore } from '../../store';
import { X, AlertCircle, AlertTriangle, CheckCircle, MessageCircle } from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import { badgesAPI } from '../../services/api';

interface NotificationItem {
  id: string;
  type: 'negative_comment' | 'stock_low' | 'ad_alert' | 'ticket';
  title: string;
  message: string;
  timestamp: string;
  severity: 'info' | 'warning' | 'danger';
}

export default function NotificationPanel() {
  const { showNotifications, setShowNotifications, badges } = useAppStore();
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);

  const generateFallbackNotifications = useCallback((): NotificationItem[] => {
    const items: NotificationItem[] = [];

    if (badges.negativeComments > 0) {
      items.push({
        id: 'neg_comment',
        type: 'negative_comment',
        title: `${badges.negativeComments} 条负面评论`,
        message: '检测到负面评论，请及时处理',
        timestamp: '刚刚',
        severity: 'danger',
      });
    }

    if (badges.csTickets > 0) {
      items.push({
        id: 'ticket',
        type: 'ticket',
        title: `${badges.csTickets} 个待处理工单`,
        message: '有新的客服工单等待处理',
        timestamp: '刚刚',
        severity: 'warning',
      });
    }

    if (badges.lowStock > 0) {
      items.push({
        id: 'stock',
        type: 'stock_low',
        title: `${badges.lowStock} 个库存预警`,
        message: '部分商品库存低于警戒线',
        timestamp: '刚刚',
        severity: 'warning',
      });
    }

    if (badges.pendingComments > 0) {
      items.push({
        id: 'pending_comment',
        type: 'negative_comment',
        title: `${badges.pendingComments} 条待回复评论`,
        message: '有评论等待回复',
        timestamp: '刚刚',
        severity: 'info',
      });
    }

    return items;
  }, [badges]);

  useEffect(() => {
    if (!showNotifications) return;
    let cancelled = false;
    badgesAPI.getCount().then(data => {
      if (!cancelled) setNotifications(Array.isArray(data) ? data : []);
    }).catch(() => {
      if (!cancelled) setNotifications(generateFallbackNotifications());
    });
    return () => { cancelled = true; };
  }, [showNotifications, generateFallbackNotifications]);

  const iconMap = {
    negative_comment: MessageCircle,
    stock_low: AlertTriangle,
    ad_alert: AlertCircle,
    ticket: CheckCircle,
  };

  const colorMap = {
    danger: 'text-alert-500 bg-alert-500/10',
    warning: 'text-warning-500 bg-warning-50',
    info: 'text-medical-500 bg-medical-500/10',
  };

  if (!showNotifications) return null;

  return (
    <>
      <div className="fixed inset-0 z-40" onClick={() => setShowNotifications(false)} />
      <div className="absolute right-0 top-16 z-50 w-80 md:w-96 bg-white rounded-lg shadow-elevated border border-slate-200 overflow-hidden">
        <div className="flex items-center justify-between px-4 py-3 border-b border-slate-100">
          <h3 className="font-semibold text-slate-900">通知中心</h3>
          <button
            onClick={() => setShowNotifications(false)}
            className="p-1 rounded-lg text-slate-400 hover:bg-slate-100 hover:text-slate-700 transition-colors"
          >
            <X size={16} />
          </button>
        </div>

        <div className="max-h-80 overflow-y-auto">
          {(!notifications || notifications.length === 0) ? (
            <div className="p-8 text-center text-slate-400 text-sm">暂无通知</div>
          ) : (
            <ul className="divide-y divide-slate-50">
              {notifications.map((n) => {
                const Icon = iconMap[n.type] || AlertCircle;
                const colorClass = colorMap[n.severity];
                return (
                  <li key={n.id} className="px-4 py-3 hover:bg-slate-50 transition-colors cursor-pointer">
                    <div className="flex gap-3">
                      <div className={`w-8 h-8 rounded-lg ${colorClass} flex items-center justify-center flex-shrink-0`}>
                        <Icon size={16} />
                      </div>
                      <div className="flex-1 min-w-0">
                        <p className="text-sm font-medium text-slate-900">{n.title}</p>
                        <p className="text-xs text-slate-500 mt-0.5">{n.message}</p>
                        <p className="text-[10px] text-slate-400 mt-1">{n.timestamp}</p>
                      </div>
                    </div>
                  </li>
                );
              })}
            </ul>
          )}
        </div>
      </div>
    </>
  );
}
