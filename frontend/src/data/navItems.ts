export interface NavItem {
  id: string;
  label: string;
  description: string;
  category: 'overview' | 'operations' | 'marketing' | 'intelligence';
  icon: string;
}

export const navItems: NavItem[] = [
  { id: 'dashboard', label: '仪表盘', description: '全局业务数据概览', category: 'overview', icon: 'LayoutDashboard' },
  { id: 'ai-agent', label: 'AI 助手', description: '智能体驱动的业务决策', category: 'overview', icon: 'Bot' },
  { id: 'execution', label: '执行', description: '工作流与自动化任务', category: 'operations', icon: 'Workflow' },
  { id: 'patient', label: '患者互动', description: 'AI 患者管理与随访', category: 'operations', icon: 'MessageCircle' },
  { id: 'product-analysis', label: '竞品分析', description: '竞品监控与舆情洞察', category: 'intelligence', icon: 'TrendingUp' },
  { id: 'content-factory', label: '内容管理', description: '医药AIGC内容生成', category: 'marketing', icon: 'Video' },
  { id: 'ad-optimization', label: '内容优化', description: '互动率监控与优化', category: 'marketing', icon: 'Zap' },
  { id: 'supply-chain', label: '药房运营', description: '药房库存与补货', category: 'operations', icon: 'Package' },
  { id: 'compliance', label: '合规审核', description: '广告法违禁词检测', category: 'operations', icon: 'Shield' },
  { id: 'doctor', label: '医生触达', description: '医生画像与学术推广', category: 'operations', icon: 'Stethoscope' },
  { id: 'collaboration', label: '协作', description: '多 Agent 协作执行', category: 'overview', icon: 'Users' },
  { id: 'approval', label: '审批', description: 'Human-in-the-Loop 审批', category: 'operations', icon: 'ShieldCheck' },
  { id: 'knowledge-base', label: '知识库', description: 'RAG 知识库管理', category: 'intelligence', icon: 'BookOpen' },
  { id: 'observability', label: '可观测', description: '系统性能监控', category: 'intelligence', icon: 'Eye' },
  { id: 'reports', label: '报告', description: '数据报告生成', category: 'intelligence', icon: 'BarChart3' },
  { id: 'ai-content', label: '智能内容', description: 'AI 选题、生成、预测、流水线', category: 'intelligence', icon: 'FileText' },
  { id: 'brain', label: '智能中枢', description: '全局策略、预算分配、自动决策', category: 'intelligence', icon: 'Brain' },
  { id: 'competitor-monitor', label: '竞品监控', description: 'AI 数据提取、热点监控', category: 'intelligence', icon: 'Monitor' },
  { id: 'attribution', label: '归因分析', description: '多渠道归因、患者旅程、漏斗分析', category: 'intelligence', icon: 'GitMerge' },
  { id: 'settings', label: '设置', description: 'Agent 与系统配置', category: 'overview', icon: 'Settings' },
];

export const navPathMap: Record<string, string> = {
  dashboard: '/dashboard',
  'ai-agent': '/ai-agent',
  execution: '/execution',
  patient: '/patient',
  'product-analysis': '/product-analysis',
  'content-factory': '/content-factory',
  'ad-optimization': '/ad-optimization',
  'supply-chain': '/supply-chain',
  compliance: '/compliance',
  doctor: '/doctor',
  collaboration: '/collaboration',
  approval: '/approval',
  'knowledge-base': '/knowledge-base',
  observability: '/observability',
  reports: '/reports',
  'ai-native': '/ai-native',
  'ai-content': '/ai-content',
  'brain': '/brain',
  'competitor-monitor': '/competitor-monitor',
  attribution: '/attribution',
  settings: '/settings',
};
