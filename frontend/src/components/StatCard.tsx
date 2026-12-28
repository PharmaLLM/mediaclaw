import { LucideIcon } from 'lucide-react';

interface StatCardProps {
  title: string;
  value: string | number;
  icon: LucideIcon;
  color: string;
  bgColor?: string;
  trend?: { value: number; isPositive: boolean };
}

export default function StatCard({ title, value, icon: Icon, color, bgColor, trend }: StatCardProps) {
  return (
    <div className="card-medical p-4">
      <div className="flex items-center justify-between">
        <div>
          <p className="text-xs font-medium text-slate-500 uppercase tracking-wide">{title}</p>
          <p className="text-2xl font-bold text-slate-900 mt-1">{value}</p>
          {trend && (
            <p className={`text-xs mt-1 ${trend.isPositive ? 'text-health-500' : 'text-alert-500'}`}>
              {trend.isPositive ? '↑' : '↓'} {Math.abs(trend.value)}%
            </p>
          )}
        </div>
        <div className={`p-2.5 rounded-lg ${bgColor || 'bg-medical-50'}`}>
          <Icon size={20} className={color} />
        </div>
      </div>
    </div>
  );
}
