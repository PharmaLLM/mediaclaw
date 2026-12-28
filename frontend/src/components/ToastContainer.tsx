import { useEffect, useRef } from 'react';
import type { Toast } from '../types';
import { useAppStore } from '../store';
import { AlertTriangle, Zap, CheckCircle, X } from 'lucide-react';

const iconMap: Record<string, typeof AlertTriangle> = {
  alert: AlertTriangle,
  action: Zap,
  reminder: CheckCircle,
};

const colorMap: Record<string, string> = {
  alert: 'border-alert-500/30 text-alert-600',
  action: 'border-medical-600/30 text-medical-600',
  reminder: 'border-health-500/30 text-health-600',
};

export default function ToastContainer() {
  const { toasts, removeToast } = useAppStore();
  const timersRef = useRef<Map<string, ReturnType<typeof setTimeout>>>(new Map());

  useEffect(() => {
    const currentIds = new Set(toasts.map((t) => t.id));
    const existingIds = new Set(timersRef.current.keys());

    existingIds.forEach((id) => {
      if (!currentIds.has(id)) {
        clearTimeout(timersRef.current.get(id));
        timersRef.current.delete(id);
      }
    });

    toasts.forEach((toast) => {
      if (!timersRef.current.has(toast.id)) {
        const timer = setTimeout(() => {
          removeToast(toast.id);
          timersRef.current.delete(toast.id);
        }, 5000);
        timersRef.current.set(toast.id, timer);
      }
    });
  }, [toasts, removeToast]);

  useEffect(() => {
    const timers = timersRef.current;
    return () => {
      timers.forEach((timer) => clearTimeout(timer));
      timers.clear();
    };
  }, []);

  if (toasts.length === 0) return null;

  return (
    <div className="fixed top-20 right-6 z-50 space-y-3">
      {toasts.map((toast: Toast) => {
        const Icon = iconMap[toast.type];
        const colors = colorMap[toast.type];
        return (
          <div
            key={toast.id}
            className="bg-white/95 backdrop-blur-xl border rounded-lg px-4 py-3 shadow-elevated max-w-sm animate-slideIn"
          >
            <div className={`flex items-start gap-3 ${colors}`}>
              <Icon size={18} className="flex-shrink-0 mt-0.5" />
              <div className="flex-1 min-w-0">
                <p className="text-sm font-medium text-slate-900">{toast.title}</p>
                <p className="text-xs text-slate-500 mt-0.5">{toast.message}</p>
              </div>
              <button
                onClick={() => removeToast(toast.id)}
                className="text-slate-400 hover:text-slate-700 transition-colors"
                aria-label="关闭通知"
              >
                <X size={14} />
              </button>
            </div>
          </div>
        );
      })}
    </div>
  );
}
