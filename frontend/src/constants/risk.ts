import { Shield, AlertTriangle } from 'lucide-react';

export const riskConfig: Record<string, { color: string; bg: string; label: string; icon: typeof AlertTriangle }> = {
  low: { color: 'text-health-700', bg: 'bg-health-50', label: '低风险', icon: Shield },
  medium: { color: 'text-warning-700', bg: 'bg-warning-50', label: '中风险', icon: AlertTriangle },
  high: { color: 'text-alert-700', bg: 'bg-alert-50', label: '高风险', icon: AlertTriangle },
  critical: { color: 'text-alert-700', bg: 'bg-alert-100', label: '严重风险', icon: AlertTriangle },
};
