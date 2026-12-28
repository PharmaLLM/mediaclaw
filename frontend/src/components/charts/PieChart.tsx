import { PieChart as RePieChart, Pie, Cell, Tooltip, ResponsiveContainer, Legend } from 'recharts';

interface DataPoint {
  name: string;
  value: number;
}

interface PieChartProps {
  data: DataPoint[];
  colors?: string[];
  height?: number;
  showLegend?: boolean;
  innerRadius?: number;
}

const defaultColors = ['#6366f1', '#22c55e', '#f59e0b', '#ef4444', '#8b5cf6', '#06b6d4', '#ec4899'];

export default function PieChart({
  data,
  colors = defaultColors,
  height = 240,
  showLegend = true,
  innerRadius = 0,
}: PieChartProps) {
  if (data.length === 0) {
    return (
      <div className="flex items-center justify-center text-slate-500 text-sm" style={{ height }}>
        暂无数据
      </div>
    );
  }

  return (
    <ResponsiveContainer width="100%" height={height}>
      <RePieChart>
        <Pie
          data={data}
          cx="50%"
          cy="50%"
          outerRadius={innerRadius > 0 ? undefined : '70%'}
          innerRadius={innerRadius > 0 ? innerRadius : undefined}
          paddingAngle={2}
          dataKey="value"
          label={({ name, percent }) => `${name} ${((percent ?? 0) * 100).toFixed(0)}%`}
          labelLine={false}
        >
          {data.map((_, index) => (
            <Cell key={`cell-${index}`} fill={colors[index % colors.length]} />
          ))}
        </Pie>
        <Tooltip
          contentStyle={{
            backgroundColor: '#171717',
            border: '1px solid #404040',
            borderRadius: '8px',
            fontSize: '12px',
            color: '#e5e5e5',
          }}
        />
        {showLegend && <Legend wrapperStyle={{ fontSize: '12px' }} />}
      </RePieChart>
    </ResponsiveContainer>
  );
}
