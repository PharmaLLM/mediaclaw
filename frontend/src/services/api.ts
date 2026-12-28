import axios from 'axios';
import type {
  DashboardMetrics, DoctorProfile, DoctorCommunication,
  DoctorCampaign, DoctorStats, GuardStats,
} from '../types';

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || '',
  withCredentials: true,
  timeout: 30000,
  headers: { 'Content-Type': 'application/json' },
});

api.interceptors.response.use(
  (response) => {
    const d = response.data;
    if (d && typeof d === 'object' && 'data' in d && d.success !== false) {
      response.data = d.data;
    }
    return response;
  },
  (error) => {
    if (error.response?.status === 401) window.dispatchEvent(new Event('editorial-session-ended'));
    const message = error.response?.data?.detail || error.response?.data?.error || error.message || '请求失败';
    console.error(`API Error: ${message}`);
    return Promise.reject(error);
  }
);

export interface Interaction {
  id: string;
  platform: string;
  author: string;
  content: string;
  language: string;
  sentiment: 'positive' | 'neutral' | 'negative';
  timestamp: string;
  replied: boolean;
  reply_draft?: string;
}

export const healthAPI = {
  check: () => api.get('/api/health').then((r) => r.data),
};

export const agentsAPI = {
  getAll: () => api.get('/api/agents').then((r) => r.data),
};

export const commentsAPI = {
  getSentimentChart: () =>
    api.get('/api/comments/sentiment-chart').then((r) => r.data),
};

export const interactionsAPI = {
  getAll: (platform = 'all', sentiment = 'all') =>
    api.get<Interaction[]>('/api/interactions', { params: { platform, sentiment } }).then((r) => r.data),
  analyze: (data: { id: string; platform: string; content: string; language: string }) =>
    api.post('/api/interactions/analyze', data).then((r) => r.data),
  reply: (id: string, reply?: string) =>
    api.post(`/api/interactions/${id}/reply`, { reply }).then((r) => r.data),
  getSentimentChart: () =>
    api.get('/api/comments/sentiment-chart').then((r) => r.data),
};

export const chatAPI = {
  send: (content: string, agentContext?: string) =>
    api.post('/api/chat', { content, agent_context: agentContext }).then((r) => r.data),
  getHistory: (sessionId = 'default', limit = 20) =>
    api.get('/api/chat/history', { params: { sessionId, limit } }).then((r) => r.data),
};

export const dashboardAPI = {
  getMetrics: () => api.get<DashboardMetrics>('/api/dashboard/metrics').then((r) => r.data),
  getTrends: () => api.get('/api/dashboard/trends').then((r) => r.data),
  getPlatformDistribution: () => api.get('/api/dashboard/platform-distribution').then((r) => r.data),
};

export const knowledgeBaseAPI = {
  getAll: () => api.get('/api/knowledge-base').then((r) => r.data),
  add: (title: string, content: string, category = 'general', tags: string[] = []) =>
    api.post('/api/knowledge-base', { title, content, category, tags }).then((r) => r.data),
  search: (q: string, topK = 5) =>
    api.get('/api/knowledge-base/search', { params: { q, top_k: topK } }).then((r) => r.data),
  delete: (docId: number) =>
    api.delete(`/api/knowledge-base/${docId}`).then((r) => r.data),
};

export const auditLogsAPI = {
  getLogs: (agent = 'all', limit = 50) =>
    api.get('/api/audit-logs', { params: { agent, limit } }).then((r) => r.data),
};

export const complianceAPI = {
  check: (content: string, contentType = 'article') =>
    api.post('/api/compliance/check', { content, content_type: contentType }).then((r) => r.data),
  chat: (userInput: string) =>
    api.post('/api/compliance/chat', userInput).then((r) => r.data),
  getAgents: () => api.get('/api/compliance/agents').then((r) => r.data),
};

export const patientAPI = {
  getSessions: (status = 'all', limit = 50) =>
    api.get('/api/patient/sessions', { params: { status, limit } }).then((r) => r.data),
  getMessages: (sessionId: string) =>
    api.get(`/api/patient/sessions/${sessionId}/messages`).then((r) => r.data),
  getStats: () =>
    api.get('/api/patient/stats').then((r) => r.data),
};

export const workflowsAPI = {
  getList: () => api.get('/api/workflows').then((r) => r.data),
  execute: (id: string) => api.post(`/api/workflows/${id}/execute`).then((r) => r.data),
};

export const contentAPI = {
  getTopics: (status = 'all', limit = 50) =>
    api.get('/api/content/topics', { params: { status, limit } }).then((r) => r.data),
  addTopic: (topic: string) =>
    api.post('/api/content/topics', { topic }).then((r) => r.data),
  getScripts: (status = 'all', limit = 50) =>
    api.get('/api/content/scripts', { params: { status, limit } }).then((r) => r.data),
  addScript: (topicId: number, title: string, content: string) =>
    api.post('/api/content/scripts', { topic_id: topicId, title, content }).then((r) => r.data),
  generate: (userInput: string) =>
    api.post('/api/content/generate', userInput).then((r) => r.data),
  getCalendar: () =>
    api.get('/api/content/calendar').then((r) => r.data),
  getStats: () =>
    api.get('/api/content/stats').then((r) => r.data),
};

export const competitorAPI = {
  getProducts: (limit = 50) =>
    api.get('/api/competitor/products', { params: { limit } }).then((r) => r.data),
  analyze: (userInput: string) =>
    api.post('/api/competitor/analyze', userInput).then((r) => r.data),
  getStats: () =>
    api.get('/api/competitor/stats').then((r) => r.data),
  addProduct: (name: string, company: string, category: string, approvalStatus: string) =>
    api.post('/api/competitor/products', { name, company, category, approval_status: approvalStatus }).then((r) => r.data),
};

export const competitorServiceAPI = {
  getTrends: () =>
    api.get('/api/competitor/trends').then((r) => r.data),
};

export const contentOptimizerAPI = {
  getCampaigns: (status = 'all', limit = 50) =>
    api.get('/api/content_optimizer/campaigns', { params: { status, limit } }).then((r) => r.data),
  createCampaign: (name: string, platform: string, budget: number, startDate: string) =>
    api.post('/api/content_optimizer/campaigns', { name, platform, budget, start_date: startDate }).then((r) => r.data),
  pauseCampaign: (id: string) =>
    api.post(`/api/content_optimizer/campaigns/${id}/pause`).then((r) => r.data),
  resumeCampaign: (id: string) =>
    api.post(`/api/content_optimizer/campaigns/${id}/resume`).then((r) => r.data),
  getMetrics: () =>
    api.get('/api/content_optimizer/metrics').then((r) => r.data),
  getStats: () =>
    api.get('/api/content_optimizer/stats').then((r) => r.data),
};

export const contentFactoryAPI = contentAPI;

export const hookGeneratorAPI = {
  generate: (topic: string, platform: string, tone: string, numVariants: number, useTrends: boolean) =>
    api.post('/api/hook-generator/generate', { topic, platform, tone, num_variants: numVariants, use_trends: useTrends }).then((r) => r.data),
  getHooks: () =>
    api.get('/api/hook-generator/hooks').then((r) => r.data),
  getTrends: () =>
    api.get('/api/hook-generator/trends').then((r) => r.data),
  saveHook: (topic: string, hookText: string, platform: string, tone: string, scriptStarter: string) =>
    api.post('/api/hook-generator/save', { topic, hook_text: hookText, platform, tone, script_starter: scriptStarter }).then((r) => r.data),
  getStats: () =>
    api.get('/api/hook-generator/stats').then((r) => r.data),
};

export const pharmacyAPI = {
  getInventory: (limit = 50) =>
    api.get('/api/pharmacy/inventory', { params: { limit } }).then((r) => r.data),
  getLowStockAlerts: () =>
    api.get('/api/pharmacy/inventory/alerts').then((r) => r.data),
  check: (userInput: string) =>
    api.post('/api/pharmacy/check', userInput).then((r) => r.data),
  getStats: () =>
    api.get('/api/pharmacy/stats').then((r) => r.data),
  addInventory: (drugName: string, specification: string, quantity: number, pharmacy: string, reorderPoint: number) =>
    api.post('/api/pharmacy/inventory', { drug_name: drugName, specification, quantity, pharmacy, reorder_point: reorderPoint }).then((r) => r.data),
  createPurchaseOrder: (drugName: string, quantity: number, supplier: string, unitCost: number) =>
    api.post('/api/pharmacy/purchase-order', { drug_name: drugName, quantity, supplier, unit_cost: unitCost }).then((r) => r.data),
  getPurchaseOrders: () =>
    api.get('/api/pharmacy/purchase-orders').then((r) => r.data),
};

export const doctorAPI = {
  getProfiles: (limit = 50, department = '', city = '', status = 'all', keyword = '') =>
    api.get<DoctorProfile[]>('/api/doctor/profiles', { params: { limit, department, city, status, keyword } }).then((r) => r.data),
  getProfile: (doctorId: string) =>
    api.get<DoctorProfile>(`/api/doctor/profiles/${doctorId}`).then((r) => r.data),
  addProfile: (profile: Omit<DoctorProfile, 'id' | 'contact_count' | 'last_contact'>) =>
    api.post('/api/doctor/profiles', profile).then((r) => r.data),
  updateProfile: (doctorId: string, profile: Partial<DoctorProfile>) =>
    api.put(`/api/doctor/profiles/${doctorId}`, profile).then((r) => r.data),
  getCommunications: (doctorId = '', limit = 50) =>
    api.get<DoctorCommunication[]>('/api/doctor/communications', { params: { doctor_id: doctorId, limit } }).then((r) => r.data),
  addCommunication: (log: Omit<DoctorCommunication, 'id' | 'created_at'>) =>
    api.post('/api/doctor/communications', log).then((r) => r.data),
  getCampaigns: (status = 'all', limit = 50) =>
    api.get<DoctorCampaign[]>('/api/doctor/campaigns', { params: { status, limit } }).then((r) => r.data),
  createCampaign: (campaign: Omit<DoctorCampaign, 'id' | 'sent_count' | 'response_count'>) =>
    api.post('/api/doctor/campaigns', campaign).then((r) => r.data),
  launchCampaign: (campaignId: string) =>
    api.post(`/api/doctor/campaigns/${campaignId}/launch`).then((r) => r.data),
  getStats: () =>
    api.get<DoctorStats>('/api/doctor/stats').then((r) => r.data),
  getDepartments: () =>
    api.get<string[]>('/api/doctor/departments').then((r) => r.data),
  getCities: () =>
    api.get<string[]>('/api/doctor/cities').then((r) => r.data),
};

export const badgesAPI = {
  getCount: () =>
    api.get('/api/badges/count').then((r) => r.data),
};

export const collaborationAPI = {
  execute: (userInput: string, sessionId = '') =>
    api.post('/api/collaboration/execute', { user_input: userInput, session_id: sessionId }, { timeout: 300000 }).then((r) => r.data),
  getBlackboards: () =>
    api.get('/api/collaboration/blackboards').then((r) => r.data),
};

export const approvalAPI = {
  getPending: () =>
    api.get('/api/approval/pending').then((r) => r.data),
  getHistory: () =>
    api.get('/api/approval/history').then((r) => r.data),
  submit: (agent: string, actionType: string, description: string, params = {}, riskLevel = 'low') =>
    api.post('/api/approval/submit', { agent, action_type: actionType, description, params, risk_level: riskLevel }).then((r) => r.data),
  approve: (requestId: string, note = '') =>
    api.post('/api/approval/approve', { request_id: requestId, note }).then((r) => r.data),
  reject: (requestId: string, note = '') =>
    api.post('/api/approval/reject', { request_id: requestId, note }).then((r) => r.data),
};

export const eventsAPI = {
  getHistory: (eventType = '', limit = 50) =>
    api.get('/api/events/history', { params: { event_type: eventType || undefined, limit } }).then((r) => r.data),
  getTriggerStatus: () =>
    api.get('/api/triggers/status').then((r) => r.data),
};

export const observabilityAPI = {
  getMetrics: () =>
    api.get('/api/observability/metrics').then((r) => r.data),
  getTraces: (limit = 20) =>
    api.get('/api/observability/traces', { params: { limit } }).then((r) => r.data),
  getAgentStats: () =>
    api.get('/api/observability/agents').then((r) => r.data),
};

export const guardrailsAPI = {
  getStats: () =>
    api.get<GuardStats>('/api/guardrails/stats').then((r) => r.data),
  getConfig: () =>
    api.get('/api/guardrails/config').then((r) => r.data),
};

export const aiNativeAPI = {
  getStatus: () =>
    api.get('/api/ai-native/status').then((r) => r.data),
  getMemoryStats: () =>
    api.get('/api/ai-native/memory/stats').then((r) => r.data),
  retrieveMemories: (params: { agent_id?: string; query?: string; limit?: number }) =>
    api.get('/api/ai-native/memory/retrieve', { params }).then((r) => r.data),
  addMemory: (data: { agent_id?: string; content: string; memory_type?: string }) =>
    api.post('/api/ai-native/memory/add', null, { params: data }).then((r) => r.data),
  searchMemories: (keyword: string, agentId = '', limit = 10) =>
    api.get('/api/ai-native/memory/search', { params: { keyword, agent_id: agentId, limit } }).then((r) => r.data),
  getWorkingContext: (agentId = '', sessionId = '') =>
    api.get('/api/ai-native/memory/context', { params: { agent_id: agentId, session_id: sessionId } }).then((r) => r.data),
  cleanupMemory: (olderThanDays = 30) =>
    api.post('/api/ai-native/memory/cleanup', null, { params: { older_than_days: olderThanDays } }).then((r) => r.data),

  getMessageStats: () =>
    api.get('/api/ai-native/messages/stats').then((r) => r.data),
  getPendingMessages: (agentId = '', limit = 50) =>
    api.get('/api/ai-native/messages/pending', { params: { agent_id: agentId, limit } }).then((r) => r.data),
  getMessageHistory: (params: { agent_id?: string; limit?: number; offset?: number }) =>
    api.get('/api/ai-native/messages/history', { params }).then((r) => r.data),
  publishMessage: (data: { target_agent: string; message_type: string; content: string; priority?: string }) =>
    api.post('/api/ai-native/messages/publish', data).then((r) => r.data),

  planTask: (userInput: string, context?: string) =>
    api.post('/api/ai-native/tasks/plan', null, { params: { user_input: userInput, context } }).then((r) => r.data),
  executeTask: (planId: string) =>
    api.post('/api/ai-native/tasks/execute', null, { params: { plan_id: planId } }).then((r) => r.data),
  getTaskPlan: (planId: string) =>
    api.get(`/api/ai-native/tasks/${planId}`).then((r) => r.data),
  listTasks: (limit = 20) =>
    api.get('/api/ai-native/tasks', { params: { limit } }).then((r) => r.data),
  getTaskStats: () =>
    api.get('/api/ai-native/tasks/stats').then((r) => r.data),

  getCorrectionHistory: (agentName = '', limit = 20) =>
    api.get('/api/ai-native/correction/history', { params: { agent_name: agentName, limit } }).then((r) => r.data),
  getCorrectionStats: () =>
    api.get('/api/ai-native/correction/stats').then((r) => r.data),
};

export const contentIntelligenceAPI = {
  recommendTopics: (params: { topic?: string; industry?: string; platform?: string; product_context?: string; limit?: number; force_refresh?: boolean }) =>
    api.post('/api/content-intelligence/topics/recommend', null, { params }).then((r) => r.data),
  getTopicHistory: (limit = 20) =>
    api.get('/api/content-intelligence/topics/history', { params: { limit } }).then((r) => r.data),
  clearTopicCache: () =>
    api.post('/api/content-intelligence/topics/cache/clear').then((r) => r.data),

  generateContent: (params: { topic: string; platform?: string; style?: string; word_count?: number; extra_context?: string }) =>
    api.post('/api/content-intelligence/content/generate', null, { params }).then((r) => r.data),
  generateMultiPlatform: (topic: string, style: string, platforms = '抖音,小红书,视频号') =>
    api.post('/api/content-intelligence/content/generate-multi-platform', null, { params: { topic, style, platforms } }).then((r) => r.data),
  getContentHistory: (limit = 20) =>
    api.get('/api/content-intelligence/content/history', { params: { limit } }).then((r) => r.data),
  getContentStats: () =>
    api.get('/api/content-intelligence/content/stats').then((r) => r.data),

  predictEffect: (params: { content: string; platform?: string; title?: string; content_type?: string }) =>
    api.post('/api/content-intelligence/effect/predict', null, { params }).then((r) => r.data),
  comparePredictions: (variants: Array<{ content: string; platform: string }>) =>
    api.post('/api/content-intelligence/effect/compare', { variants }).then((r) => r.data),

  runPipeline: (params: { topic: string; platform?: string; style?: string; platforms?: string; run_compliance_check?: boolean; run_effect_prediction?: boolean }) =>
    api.post('/api/content-intelligence/pipeline/run', null, { params }).then((r) => r.data),
  getPipelineHistory: (limit = 10) =>
    api.get('/api/content-intelligence/pipeline/history', { params: { limit } }).then((r) => r.data),
  getPipelineStats: () =>
    api.get('/api/content-intelligence/pipeline/stats').then((r) => r.data),
};

export const brainAPI = {
  generateStrategy: (context = '') =>
    api.post('/api/brain/strategy/generate', null, { params: { context } }).then((r) => r.data),
  getCurrentStrategy: () =>
    api.get('/api/brain/strategy/current').then((r) => r.data),
  getStrategyHistory: (limit = 5) =>
    api.get('/api/brain/strategy/history', { params: { limit } }).then((r) => r.data),

  allocateBudget: (totalBudget = 100000, minCompliancePct = 5.0) =>
    api.post('/api/brain/budget/allocate', null, { params: { total_budget: totalBudget, min_compliance_pct: minCompliancePct } }).then((r) => r.data),
  getBudgetHistory: (limit = 10) =>
    api.get('/api/brain/budget/history', { params: { limit } }).then((r) => r.data),

  evaluateDecision: (eventType: string, currentValue: number, context = '') =>
    api.post('/api/brain/decision/evaluate', null, { params: { event_type: eventType, current_value: currentValue, context } }).then((r) => r.data),
  getDecisionHistory: (limit = 20) =>
    api.get('/api/brain/decision/history', { params: { limit } }).then((r) => r.data),
  getDecisionStats: () =>
    api.get('/api/brain/decision/stats').then((r) => r.data),

  optimizeROI: (roiData: Record<string, unknown> | null = null) =>
    api.post('/api/brain/roi/optimize', roiData).then((r) => r.data),
  getROIHistory: (limit = 10) =>
    api.get('/api/brain/roi/history', { params: { limit } }).then((r) => r.data),

  getStatus: () =>
    api.get('/api/brain/status').then((r) => r.data),
};

export const attributionAPI = {
  getContentAttribution: (model = 'last_touch', startDate?: string, endDate?: string, channel?: string) =>
    api.get('/api/attribution/content', { params: { model, start_date: startDate, end_date: endDate, channel } }).then((r) => r.data),
  getContentAttributionDetail: (contentId: string, model = 'last_touch') =>
    api.get(`/api/attribution/content/${contentId}`, { params: { model } }).then((r) => r.data),
  getPatientJourney: (patientId: string, startDate?: string, endDate?: string) =>
    api.get(`/api/attribution/patient-journey/${patientId}`, { params: { start_date: startDate, end_date: endDate } }).then((r) => r.data),
  getPatientJourneySummary: (startDate?: string, endDate?: string) =>
    api.get('/api/attribution/patient-journey/summary', { params: { start_date: startDate, end_date: endDate } }).then((r) => r.data),
  getMultiChannelAttribution: (model = 'last_touch', startDate?: string, endDate?: string) =>
    api.get('/api/attribution/multi-channel', { params: { model, start_date: startDate, end_date: endDate } }).then((r) => r.data),
  getChannelSynergy: (startDate?: string, endDate?: string) =>
    api.get('/api/attribution/channel-synergy', { params: { start_date: startDate, end_date: endDate } }).then((r) => r.data),
  getFunnel: (startDate?: string, endDate?: string, channel?: string) =>
    api.get('/api/attribution/funnel', { params: { start_date: startDate, end_date: endDate, channel } }).then((r) => r.data),
  getFunnelBottlenecks: (startDate?: string, endDate?: string) =>
    api.get('/api/attribution/funnel/bottlenecks', { params: { start_date: startDate, end_date: endDate } }).then((r) => r.data),
  getKolPerformance: (kolId?: string, startDate?: string, endDate?: string) =>
    api.get('/api/attribution/kol-performance', { params: { kol_id: kolId, start_date: startDate, end_date: endDate } }).then((r) => r.data),
  getCacLtv: (startDate?: string, endDate?: string, channel?: string) =>
    api.get('/api/attribution/cac-ltv', { params: { start_date: startDate, end_date: endDate, channel } }).then((r) => r.data),
  getAttributionModels: () =>
    api.get('/api/attribution/models').then((r) => r.data),
  getModelComparison: (startDate?: string, endDate?: string) =>
    api.get('/api/attribution/model-comparison', { params: { start_date: startDate, end_date: endDate } }).then((r) => r.data),
  getRoiTrend: (startDate?: string, endDate?: string, channel?: string) =>
    api.get('/api/attribution/roi-trend', { params: { start_date: startDate, end_date: endDate, channel } }).then((r) => r.data),
  getHistoricalAttribution: (startDate: string, endDate: string, metric = 'total_revenue', modelType?: string, channel?: string) =>
    api.get('/api/attribution/historical', { params: { start_date: startDate, end_date: endDate, metric, model_type: modelType, channel } }).then((r) => r.data),
  recordTouchpoint: (data: { patient_id: string; touchpoint_type: string; content_id?: string; kol_id?: string; channel?: string; platform?: string; session_id?: string; metadata?: Record<string, unknown> }) =>
    api.post('/api/attribution/touchpoint', data).then((r) => r.data),
  recordConversion: (data: { patient_id: string; conversion_type: string; value?: number; product_id?: string; pharmacy_id?: string; attributed_content_ids?: string[]; attributed_channel?: string }) =>
    api.post('/api/attribution/conversion', data).then((r) => r.data),
  runAttribution: (data: { patient_id: string; model?: string; conversion_value?: number }) =>
    api.post('/api/attribution/run-attribution', data).then((r) => r.data),
  createSnapshot: (data: { model_type?: string; snapshot_date?: string }) =>
    api.post('/api/attribution/snapshot', data).then((r) => r.data),
  getConversions: (patientId?: string, conversionType?: string, startDate?: string, endDate?: string) =>
    api.get('/api/attribution/conversions', { params: { patient_id: patientId, conversion_type: conversionType, start_date: startDate, end_date: endDate } }).then((r) => r.data),
  getConversionsByContent: (startDate?: string, endDate?: string) =>
    api.get('/api/attribution/conversions/by-content', { params: { start_date: startDate, end_date: endDate } }).then((r) => r.data),
};

export default api;
