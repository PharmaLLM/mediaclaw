export interface User {
  id: string;
  name: string;
  avatar?: string;
  email: string;
}

export interface Agent {
  id: string;
  name: string;
  icon: string;
  description: string;
  enabled: boolean;
  status: 'running' | 'stopped' | 'error';
  stats: AgentStats;
}

export interface AgentStats {
  totalActions: number;
  successRate: number;
  lastRun?: string;
}

export interface Comment {
  id: string;
  platform: 'wechat' | 'douyin' | 'xiaohongshu' | 'bilibili';
  author: string;
  avatar?: string;
  content: string;
  language: string;
  sentiment: 'positive' | 'neutral' | 'negative';
  timestamp: string;
  replied: boolean;
  replyDraft?: string;
}

export interface PatientInteraction {
  id: string;
  patient_id: string;
  patient_name: string;
  content: string;
  platform: string;
  sentiment: 'positive' | 'neutral' | 'negative';
  intent: string;
  timestamp: string;
  replied: boolean;
}

export interface Message {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  timestamp: string;
}

export interface Toast {
  id: string;
  type: 'alert' | 'action' | 'reminder';
  title: string;
  message: string;
  timestamp: number;
}

export interface NavItem {
  id: string;
  label: string;
  icon: string;
  badge?: number;
}

export interface DashboardMetrics {
  pendingInteractions: number;
  autoReplyRate: number;
  activeSessions: number;
  contentCount: number;
  complianceScore: number;
  patientSatisfaction: number;
}

export interface ContentTopic {
  id: number;
  topic: string;
  platform: string;
  priority: 'low' | 'normal' | 'high';
  status: 'pending' | 'in_progress' | 'completed';
  created_at: string;
}

export interface ContentScript {
  id: number;
  topic_id: number;
  title: string;
  content: string;
  platform: string;
  format: 'video' | 'image' | 'text';
  status: 'draft' | 'review' | 'published';
  created_at: string;
}

export interface ContentCalendarEvent {
  id: number;
  script_id: number;
  platform: string;
  scheduled_at: string;
  status: 'scheduled' | 'published' | 'cancelled';
}

export interface ContentFactoryStats {
  total_topics: number;
  total_scripts: number;
  published_count: number;
  scheduled_count: number;
}

export interface CompetitorProduct {
  id: string;
  name: string;
  company: string;
  category: string;
  approval_status: string;
  market_share: number;
  status: 'monitoring' | 'alert' | 'normal';
  created_at: string;
}

export interface CompetitorTrend {
  id: number;
  product_id: string;
  platform: string;
  trend_score: number;
  mention_count: number;
  sentiment: 'positive' | 'neutral' | 'negative';
  created_at: string;
}

export interface CompetitorAnalysisStats {
  total_competitors: number;
  monitoring_count: number;
  alert_count: number;
  trending_count: number;
}

export interface ContentCampaign {
  id: string;
  name: string;
  platform: string;
  budget: number;
  start_date: string;
  status: 'active' | 'paused' | 'completed';
  created_at: string;
}

export interface ContentMetrics {
  id: number;
  campaign_id: string;
  views: number;
  likes: number;
  shares: number;
  comments: number;
  engagement_rate: number;
  date: string;
}

export interface ContentOptimizationStats {
  total_campaigns: number;
  active_campaigns: number;
  avg_engagement_rate: number;
  total_views: number;
}

export interface PharmacyInventory {
  id: number;
  drug_name: string;
  specification: string;
  quantity: number;
  pharmacy: string;
  reorder_point: number;
  status: 'in_stock' | 'low_stock' | 'out_of_stock';
  created_at: string;
}

export interface SalesForecast {
  id: number;
  drug_id: string;
  predicted_sales: number;
  confidence_level: number;
  forecast_date: string;
  created_at: string;
}

export interface PurchaseOrder {
  id: string;
  drug_id: string;
  drug_name: string;
  quantity: number;
  supplier: string;
  unit_cost: number;
  total_cost: number;
  status: 'pending' | 'approved' | 'shipped' | 'received';
  created_at: string;
}

export interface PharmacyStats {
  total_inventory_items: number;
  low_stock_count: number;
  pending_orders: number;
  total_forecast_value: number;
}

export interface HookVariant {
  id?: number;
  topic: string;
  hook_text?: string;
  hook?: string;
  platform: string;
  tone: string;
  variant_index?: number;
  script_starter?: string;
  emotion_trigger?: string;
  suitable_for?: string;
  status?: string;
  created_at?: string;
}

export interface TrendKeyword {
  keyword: string;
  platform: string;
  search_volume: number;
  trend_direction: string;
  recorded_at: string;
}

export interface HookStats {
  total_hooks: number;
  draft_hooks: number;
  selected_hooks: number;
}

export interface ApprovalItem {
  id: string;
  agent: string;
  action_type: string;
  description: string;
  risk_level: 'low' | 'medium' | 'high' | 'critical';
  created_at: number;
  status: 'pending' | 'approved' | 'rejected';
}

export interface CollaborationSession {
  session_id: string;
  summary: string;
  subtask_results: Array<{
    id: string;
    agent: string;
    description: string;
    status: 'completed' | 'failed' | 'pending';
    result: Record<string, unknown>;
    error: string;
  }>;
  duration_ms: number;
}

export interface EventLog {
  id: number;
  event_type: string;
  source: string;
  data: Record<string, unknown>;
  timestamp: number;
}

export interface ObservabilityMetrics {
  total_requests: number;
  total_errors: number;
  total_tool_calls: number;
  total_llm_tokens: number;
  avg_latency_ms: number;
  p95_latency_ms: number;
  error_rate: number;
  uptime_seconds: number;
}

export interface AgentTrace {
  trace_id: string;
  agent_name: string;
  intent: string;
  user_input: string;
  response: string;
  latency_ms: number;
  tool_calls: Record<string, unknown>[];
  error: string;
}

export interface AgentStat {
  name: string;
  count: number;
  errors: number;
  avg_latency_ms: number;
}

export interface KnowledgeDoc {
  id: number;
  title: string;
  content: string;
  category: string;
  tags: string[];
  created_at: string;
}

export interface ComplianceResult {
  passed: boolean;
  violations: string[];
  suggestions: string[];
  risk_level: 'low' | 'medium' | 'high' | 'critical';
}

export interface DoctorProfile {
  id: string;
  name: string;
  title: string;
  hospital: string;
  department: string;
  specialty: string;
  city: string;
  level: string;
  phone?: string;
  tags: string[];
  status: 'active' | 'inactive';
  contact_count: number;
  last_contact?: string;
}

export interface DoctorCommunication {
  id: string;
  doctor_id: string;
  doctor_name: string;
  type: string;
  channel: string;
  content: string;
  outcome?: string;
  follow_up_needed: boolean;
  follow_up_date?: string;
  created_at: string;
}

export interface DoctorCampaign {
  id: string;
  name: string;
  type: string;
  channels: string[];
  target_department?: string;
  target_level?: string;
  message_template?: string;
  scheduled_date?: string;
  status: 'draft' | 'scheduled' | 'active' | 'completed' | 'paused';
  sent_count: number;
  response_count: number;
}

export interface DoctorStats {
  total_profiles: number;
  active_doctors: number;
  interactions_count: number;
  response_rate: number;
}

export interface FunnelStage {
  stage: string;
  type: string;
  count: number;
  conversion_rate: number;
  overall_rate: number;
}

export interface ChannelData {
  channel: string;
  total_conversions: number;
  total_revenue: number;
  unique_patients: number;
  total_touchpoints: number;
  revenue_share?: number;
  conversion_share?: number;
}

export interface ContentAttribution {
  content_id: string;
  channel: string;
  total_conversions: number;
  total_revenue: number;
  unique_patients: number;
  avg_weight: number;
}

export interface FunnelBottleneck {
  stage: string;
  next_stage: string;
  count: number;
  next_count: number;
  drop_off_rate: number;
}

export interface CacLtvData {
  cac: Array<{ channel?: string; cac: number }>;
  ltv: { avg_ltv: number; median_ltv: number };
  ltv_cac_ratios: Array<{ channel?: string; ltv_cac_ratio: number }>;
}

export interface AttributionModel {
  model: string;
  total_revenue: number;
  total_conversions: number;
  channels_count: number;
}

export interface AttributionModelInfo {
  id: string;
  name: string;
  description: string;
}

export interface GuardStats {
  total_checks: number;
  blocks: number;
  pass_rate: number;
}

export interface WSPayload {
  comment_new: { id: string; platform: string; content: string };
  data_update: { source: string; type: string };
  notification: { title: string; message: string; type: string };
  pong: null;
}
