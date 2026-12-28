interface StatusBadgeProps {
  status: string;
  variant?: 'default' | 'priority' | 'inventory' | 'ad';
}

const colorMap: Record<string, string> = {
  active: 'bg-health-50 text-health-700 ring-health-500/30',
  running: 'bg-health-50 text-health-700 ring-health-500/30',
  published: 'bg-health-50 text-health-700 ring-health-500/30',
  resolved: 'bg-health-50 text-health-700 ring-health-500/30',
  received: 'bg-health-50 text-health-700 ring-health-500/30',
  in_stock: 'bg-health-50 text-health-700 ring-health-500/30',
  approved: 'bg-medical-50 text-medical-700 ring-medical-500/30',
  pending: 'bg-surface-100 text-surface-500 ring-surface-200/30',
  draft: 'bg-surface-100 text-surface-500 ring-surface-200/30',
  monitoring: 'bg-surface-100 text-surface-500 ring-surface-200/30',
  scheduled: 'bg-surface-100 text-surface-500 ring-surface-200/30',
  in_progress: 'bg-warning-50 text-warning-700 ring-warning-500/30',
  review: 'bg-warning-50 text-warning-700 ring-warning-500/30',
  shipped: 'bg-warning-50 text-warning-700 ring-warning-500/30',
  low_stock: 'bg-warning-50 text-warning-700 ring-warning-500/30',
  paused: 'bg-warning-50 text-warning-700 ring-warning-500/30',
  negative: 'bg-alert-50 text-alert-700 ring-alert-500/30',
  high: 'bg-warning-50 text-warning-700 ring-warning-500/30',
  urgent: 'bg-alert-50 text-alert-700 ring-alert-500/30',
  out_of_stock: 'bg-alert-50 text-alert-700 ring-alert-500/30',
  completed: 'bg-brand-50 text-brand-700 ring-medical-500/30',
  closed: 'bg-brand-50 text-brand-700 ring-medical-500/30',
  normal: 'bg-medical-50 text-medical-700 ring-medical-500/30',
  low: 'bg-surface-100 text-surface-500 ring-surface-200/30',
  open: 'bg-medical-50 text-medical-700 ring-medical-500/30',
  medium: 'bg-warning-50 text-warning-700 ring-warning-500/30',
  neutral: 'bg-surface-100 text-surface-500 ring-surface-200/30',
  positive: 'bg-health-50 text-health-700 ring-health-500/30',
};

const labelMap: Record<string, string> = {
  active: '活跃',
  running: '运行中',
  published: '已发布',
  resolved: '已解决',
  received: '已接收',
  in_stock: '充足',
  approved: '已批准',
  pending: '待处理',
  draft: '草稿',
  monitoring: '监控中',
  scheduled: '已排期',
  in_progress: '进行中',
  review: '审核中',
  shipped: '运输中',
  low_stock: '低库存',
  paused: '已暂停',
  negative: '负面',
  high: '高',
  urgent: '紧急',
  out_of_stock: '缺货',
  completed: '已完成',
  closed: '已关闭',
  normal: '普通',
  low: '低',
  open: '开放',
  medium: '中',
  neutral: '中性',
  positive: '正面',
};

export default function StatusBadge({ status, variant = 'default' }: StatusBadgeProps) {
  const colors = colorMap[status] || 'bg-surface-100 text-surface-500 ring-surface-200/30';
  const label = labelMap[status] || status;

  const sizeClass = variant === 'priority' || variant === 'inventory'
    ? 'px-2.5 py-1 text-xs'
    : variant === 'ad'
    ? 'px-2 py-0.5 text-xs'
    : 'px-2.5 py-1 text-xs';

  return (
    <span className={`inline-flex items-center rounded-full ring-1 ring-inset font-medium ${sizeClass} ${colors}`}>
      {label}
    </span>
  );
}
