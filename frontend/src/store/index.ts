import { create } from 'zustand';
import type { User, Agent, Message, Toast, Comment } from '../types';
import api from '../services/api';
import { agentIconMap } from '../constants/agents';

export type BadgeCounts = { notifications: number; csTickets: number; pendingComments: number; lowStock: number; negativeComments: number };

interface AppState {
  user: User | null;
  agents: Agent[];
  activeNav: string;
  messages: Message[];
  isTyping: boolean;
  wsConnected: boolean;
  toasts: Toast[];
  comments: Comment[];
  selectedSession: string | null;
  selectedCampaign: string | null;
  activeTabs: Record<string, string>;
  badges: BadgeCounts;
  showNotifications: boolean;

  setUser: (user: User | null) => void;
  setAgents: (agents: Agent[]) => void;
  setActiveNav: (id: string) => void;
  setShowNotifications: (show: boolean) => void;
  addMessage: (message: Message) => void;
  setTyping: (typing: boolean) => void;
  setWsConnected: (connected: boolean) => void;
  addToast: (toast: Omit<Toast, 'id' | 'timestamp'>) => void;
  removeToast: (id: string) => void;
  setComments: (comments: Comment[]) => void;
  updateCommentReply: (id: string, draft: string) => void;
  setSelectedSession: (sessionId: string | null) => void;
  setSelectedCampaign: (campaignId: string | null) => void;
  setActiveTab: (agentId: string, tab: string) => void;
  setBadges: (badges: BadgeCounts) => void;
  fetchBadges: () => Promise<void>;
  fetchAgents: () => Promise<void>;
}

export const useAppStore = create<AppState>((set) => ({
  user: null,
  agents: [],
  activeNav: 'dashboard',
  messages: [],
  isTyping: false,
  wsConnected: false,
  toasts: [],
  comments: [],
  selectedSession: null,
  selectedCampaign: null,
  activeTabs: {},
  badges: { notifications: 0, csTickets: 0, pendingComments: 0, lowStock: 0, negativeComments: 0 },
  showNotifications: false,

  setUser: (user) => set({ user }),
  setAgents: (agents) => set({ agents }),
  setActiveNav: (id) => set({ activeNav: id }),
  setShowNotifications: (show) => set({ showNotifications: show }),
  addMessage: (message) => set((state) => ({ messages: [...state.messages, message] })),
  setTyping: (typing) => set({ isTyping: typing }),
  setWsConnected: (connected) => set({ wsConnected: connected }),
  addToast: (toast) => set((state) => ({
    toasts: [...state.toasts, { ...toast, id: Date.now().toString(), timestamp: Date.now() }]
  })),
  removeToast: (id) => set((state) => ({
    toasts: state.toasts.filter((t) => t.id !== id)
  })),
  setComments: (comments) => set({ comments }),
  updateCommentReply: (id, draft) => set((state) => ({
    comments: state.comments.map((c) =>
      c.id === id ? { ...c, replyDraft: draft } : c
    )
  })),
  setSelectedSession: (sessionId) => set({ selectedSession: sessionId }),
  setSelectedCampaign: (campaignId) => set({ selectedCampaign: campaignId }),
  setActiveTab: (agentId, tab) => set((state) => ({
    activeTabs: { ...state.activeTabs, [agentId]: tab }
  })),
  setBadges: (badges) => set({ badges }),
  fetchBadges: async () => {
    try {
      const data = await api.get('/api/badges/count').then((r) => r.data);
      set({ badges: data });
    } catch (error) {
      console.error('Failed to fetch badges:', error);
    }
  },
  fetchAgents: async () => {
    try {
      const data = await api.get('/api/agents/list').then((r) => r.data);
      const mapped: Agent[] = (Array.isArray(data) ? data : []).map((a: Record<string, unknown>) => ({
        id: a.id as string || '',
        name: (a.display_name || a.name) as string || '',
        icon: agentIconMap[a.name as string] || 'Bot',
        description: a.description as string || '',
        enabled: Boolean(a.enabled),
        status: (a.status as 'running' | 'stopped') || 'running',
        stats: { totalActions: 0, successRate: 0 },
      }));
      set({ agents: mapped });
    } catch (error) {
      console.error('Failed to fetch agents:', error);
    }
  },
}));
