import { useState, useEffect } from 'react';
import api, { agentsAPI, eventsAPI, approvalAPI, guardrailsAPI, knowledgeBaseAPI, contentFactoryAPI } from '../services/api';
import type { EventLog, ApprovalItem, Agent, KnowledgeDoc, GuardStats } from '../types';

interface OverviewMetrics {
  pendingComments: number;
  totalComments: number;
  autoReplyRate: number;
  activeSessions: number;
}

type OverviewAgent = Pick<Agent, 'id' | 'name' | 'description' | 'enabled'> & { display_name?: string };

interface DashboardData {
  metrics: OverviewMetrics | null;
  contentCount: number | null;
  agents: OverviewAgent[] | null;
  events: EventLog[] | null;
  pendingApprovals: ApprovalItem[] | null;
  guardStats: GuardStats | null;
  kbDocs: KnowledgeDoc[] | null;
  loading: boolean;
  error: string | null;
}

export function useDashboardData(refreshInterval = 30000): DashboardData {
  const [data, setData] = useState<DashboardData>({
    metrics: null,
    contentCount: null,
    agents: null,
    events: null,
    pendingApprovals: null,
    guardStats: null,
    kbDocs: null,
    loading: true,
    error: null,
  });

  useEffect(() => {
    let cancelled = false;

    const fetchData = async () => {
      const [metrics, agents, events, pendingApprovals, guardStats, kbDocs, contentCount] = await Promise.all([
        api.get<OverviewMetrics>('/api/dashboard/metrics').then(response => response.data).catch(() => null),
        agentsAPI.getAll().then((data: OverviewAgent[]) => Array.isArray(data) ? data : null).catch(() => null),
        eventsAPI.getHistory('', 15).then((data: EventLog[]) => Array.isArray(data) ? data : null).catch(() => null),
        approvalAPI.getPending().then((data: ApprovalItem[]) => Array.isArray(data) ? data : null).catch(() => null),
        guardrailsAPI.getStats().catch(() => null),
        knowledgeBaseAPI.getAll().then((data: { documents: KnowledgeDoc[] }) => data.documents ?? null).catch(() => null),
        contentFactoryAPI.getStats().then((data: { total_scripts: number }) => data.total_scripts ?? null).catch(() => null),
      ]);
      if (cancelled) return;
      const incomplete = [metrics, agents, events, pendingApprovals, guardStats, kbDocs, contentCount].some(value => value === null);
      setData({ metrics, agents, events, pendingApprovals, guardStats, kbDocs, contentCount,
        loading: false, error: incomplete ? '部分指标暂不可用，稍后会自动重试。' : null });
    };

    fetchData();
    const interval = setInterval(fetchData, refreshInterval);
    return () => {
      cancelled = true;
      clearInterval(interval);
    };
  }, [refreshInterval]);

  return data;
}
