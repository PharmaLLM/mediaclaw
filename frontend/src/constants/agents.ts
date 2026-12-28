import { Bot, Sparkles, MessageCircle, Package, TrendingUp, Brain } from 'lucide-react';

export const agentConfig: Record<string, { icon: typeof Bot; color: string; bg: string; label: string }> = {
  content_agent: { icon: Sparkles, color: 'text-medical-600', bg: 'bg-medical-50', label: '内容创作' },
  patient_agent: { icon: MessageCircle, color: 'text-medical-600', bg: 'bg-medical-50', label: '患者运营' },
  operations_agent: { icon: TrendingUp, color: 'text-medical-600', bg: 'bg-medical-50', label: '商业运营' },
  doctor_agent: { icon: Bot, color: 'text-medical-600', bg: 'bg-medical-50', label: '医生触达' },
  general_agent: { icon: Bot, color: 'text-slate-500', bg: 'bg-slate-100', label: '通用助手' },
  general: { icon: Bot, color: 'text-slate-500', bg: 'bg-slate-100', label: '通用助手' },
  task_planner: { icon: Brain, color: 'text-medical-600', bg: 'bg-medical-50', label: '任务规划' },
  // Legacy agent name mappings (for backward compatibility with existing chat messages)
  compliance_agent: { icon: Sparkles, color: 'text-warning-600', bg: 'bg-warning-50', label: '合规审核' },
  hook_agent: { icon: Sparkles, color: 'text-medical-600', bg: 'bg-medical-50', label: 'Hook 生成' },
  content_optimizer_agent: { icon: Sparkles, color: 'text-medical-600', bg: 'bg-medical-50', label: '内容优化' },
  competitor_agent: { icon: TrendingUp, color: 'text-medical-600', bg: 'bg-medical-50', label: '竞品分析' },
  pharmacy_agent: { icon: Package, color: 'text-medical-600', bg: 'bg-medical-50', label: '药房运营' },
  analytics_agent: { icon: TrendingUp, color: 'text-medical-600', bg: 'bg-medical-50', label: '数据分析' },
  knowledge_agent: { icon: Bot, color: 'text-medical-600', bg: 'bg-medical-50', label: '知识管理' },
  // Legacy aliases
  comment_service: { icon: MessageCircle, color: 'text-medical-600', bg: 'bg-medical-50', label: '患者互动' },
  customer_service: { icon: MessageCircle, color: 'text-medical-600', bg: 'bg-medical-50', label: '患者服务' },
  ad_optimizer: { icon: Sparkles, color: 'text-warning-600', bg: 'bg-warning-50', label: '内容优化' },
  product_analyst: { icon: TrendingUp, color: 'text-medical-600', bg: 'bg-medical-50', label: '竞品分析' },
  supply_chain: { icon: Package, color: 'text-medical-600', bg: 'bg-medical-50', label: '药房运营' },
  content_factory: { icon: Sparkles, color: 'text-medical-600', bg: 'bg-medical-50', label: '内容创作' },
  dashboard: { icon: TrendingUp, color: 'text-health-600', bg: 'bg-health-50', label: '仪表盘' },
  hook_generator: { icon: Sparkles, color: 'text-medical-600', bg: 'bg-medical-50', label: 'Hook 生成' },
};

export const agentIconMap: Record<string, string> = Object.fromEntries(
  Object.entries(agentConfig).map(([key, val]) => [key, val.icon.displayName || 'Bot'])
);
