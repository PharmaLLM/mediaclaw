import { useState, useEffect } from 'react';
import { Send, ArrowRight } from 'lucide-react';
import { agentsAPI } from '../services/api';
import { agentConfig } from '../constants/agents';
import MarkdownRenderer from '../components/MarkdownRenderer';
import { PageHeading } from '../editorial/Workspace';

interface Message {
  id: string;
  type: 'user' | 'ai' | 'system' | 'agent-switch';
  text: string;
  timestamp: Date;
  agent?: string;
  intent?: string;
  suggestions?: string[];
}

export default function ChatPage() {
  const [messages, setMessages] = useState<Message[]>([
    { id: 'welcome', type: 'system', text: '你好！我是医药新媒体 AI 助手。我可以帮你管理患者互动、审核内容合规、生成科普内容等。', timestamp: new Date() },
  ]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [currentAgent, setCurrentAgent] = useState<string>('general');
  const [agents, setAgents] = useState<Array<{ name: string; enabled: boolean }>>([]);
  const [activeSuggestions, setActiveSuggestions] = useState<string[]>([
    '分析一下近期的患者互动趋势',
    '优化内容发布策略',
    '检查药品库存状态',
  ]);

  useEffect(() => {
    agentsAPI.getAll().then((res: { agents?: { name: string; enabled: boolean }[] } | { name: string; enabled: boolean }[]) => {
      setAgents(Array.isArray(res) ? res : res.agents || []);
    }).catch(() => setAgents([]));
  }, []);

  const handleSend = async () => {
    if (!input.trim()) return;

    const userMessage: Message = {
      id: Date.now().toString(),
      type: 'user',
      text: input,
      timestamp: new Date(),
    };
    setMessages(prev => [...prev, userMessage]);
    setInput('');
    setLoading(true);

    try {
      const controller = new AbortController();
      const timeoutId = setTimeout(() => controller.abort(), 300000);

      const res = await fetch('/api/agents/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ user_input: input }),
        signal: controller.signal,
      });

      clearTimeout(timeoutId);

      if (!res.ok) {
        throw new Error(`HTTP ${res.status}`);
      }

      const data = await res.json();

      const aiMessage: Message = {
        id: (Date.now() + 1).toString(),
        type: 'ai',
        text: data.summary || data.message || '抱歉，我没有返回有效信息。',
        timestamp: new Date(),
        agent: data.agent || 'general',
        intent: data.intent || '',
        suggestions: data.suggestions || [],
      };
      setMessages(prev => [...prev, aiMessage]);
      setCurrentAgent(data.agent || 'general');
      setActiveSuggestions(data.suggestions || []);
    } catch (err) {
      let errorMsg = '抱歉，我现在无法处理你的请求。请稍后再试。';
      if (err instanceof Error && err.name === 'AbortError') {
        errorMsg = '请求超时，AI 正在思考中，请稍后重试。';
      } else if (err instanceof Error && err.message) {
        errorMsg = `连接失败: ${err.message}`;
      }
      setMessages(prev => [...prev, {
        id: (Date.now() + 1).toString(),
        type: 'ai',
        text: errorMsg,
        timestamp: new Date(),
      }]);
    } finally {
      setLoading(false);
    }
  };

  const handleSuggestionClick = (text: string) => {
    setInput(text);
  };

  const formatTime = (date: Date) => {
    return date.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' });
  };

  const agentInfo = agentConfig[currentAgent] || agentConfig.general;
  const AgentIcon = agentInfo.icon;

  return (
    <div className="workspace-fill">
      <div className="page-toolbar mb-4">
        <PageHeading title="AI 助手" description={`${agentInfo.label} · ${agents.filter(a => a.enabled).length} 个 Agent 在线`} />
        <div className="flex items-center gap-1.5">
          <div className={`p-2 rounded-xl ${agentInfo.bg}`}>
            <AgentIcon size={20} className={agentInfo.color} />
          </div>
          {agents.slice(0, 4).map(agent => {
            const config = agentConfig[agent.name] || agentConfig.general;
            const Icon = config.icon;
            return (
              <div
                key={agent.name}
                className={`p-1.5 rounded-lg transition-all ${
                  agent.name === currentAgent
                    ? `${config.bg} ${config.color} ring-1 ring-current`
                    : 'text-slate-400'
                }`}
                title={`${agent.name} (${agent.enabled ? '已启用' : '已禁用'})`}
              >
                <Icon size={14} />
              </div>
            );
          })}
          {agents.length > 4 && (
            <span className="text-xs text-slate-400 px-1">+{agents.length - 4}</span>
          )}
        </div>
      </div>

      <div className="flex-1 min-h-0 overflow-y-auto space-y-4 pr-2 pb-4">
        {messages.map((msg) => (
            <div
              key={msg.id}
              className={`animate-fadeIn flex ${msg.type === 'user' ? 'justify-end' : msg.type === 'agent-switch' ? 'justify-center' : 'justify-start'}`}
            >
              {msg.type === 'system' && (
                <div className="bg-slate-100 rounded-xl px-4 py-3 max-w-3xl">
                  <MarkdownRenderer content={msg.text} />
                </div>
              )}

              {msg.type === 'agent-switch' && msg.agent && (
                <div className="flex items-center gap-2 bg-slate-50 rounded-full px-3 py-1">
                  <ArrowRight size={12} className="text-medical-600" />
                  <span className="text-xs text-medical-600">已切换到 {agentConfig[msg.agent]?.label || msg.agent}</span>
                </div>
              )}

              {msg.type === 'user' && (
                <div className="bg-medical-600 rounded-2xl px-4 py-3 max-w-2xl">
                  <p className="text-sm" style={{ color: 'white' }}>{msg.text}</p>
                  <p className="text-[10px] mt-1 text-right" style={{ color: 'rgba(255,255,255,0.6)' }}>{formatTime(msg.timestamp)}</p>
                </div>
              )}

              {msg.type === 'ai' && (
                <div className="flex gap-3 max-w-3xl">
                  <div className="flex-shrink-0 mt-1">
                    {msg.agent && (
                      (() => {
                        const config = agentConfig[msg.agent] || agentConfig.general;
                        const Icon = config.icon;
                        return (
                          <div className={`p-1.5 rounded-lg ${config.bg}`}>
                            <Icon size={16} className={config.color} />
                          </div>
                        );
                      })()
                    )}
                  </div>
                  <div>
                    <div className="flex items-center gap-2 mb-1">
                      {msg.agent && (
                        <span className={`text-[10px] px-2 py-0.5 rounded-full ${agentConfig[msg.agent]?.bg || 'bg-slate-100'} ${agentConfig[msg.agent]?.color || 'text-slate-500'}`}>
                          {agentConfig[msg.agent]?.label || msg.agent}
                        </span>
                      )}
                      {msg.intent && (
                        <span className="text-[10px] text-slate-400">{msg.intent}</span>
                      )}
                    </div>
                    <div className="bg-white border border-slate-200 shadow-sm rounded-2xl px-4 py-3">
                      <MarkdownRenderer content={msg.text} />
                    </div>
                    <p className="text-[10px] text-slate-400 mt-1">{formatTime(msg.timestamp)}</p>

                    {msg.suggestions && msg.suggestions.length > 0 && (
                      <div className="flex flex-wrap gap-1.5 mt-2">
                        {msg.suggestions.map((s, i) => (
                          <button
                            key={i}
                            onClick={() => handleSuggestionClick(s)}
                            className="px-2.5 py-1 bg-slate-100 text-slate-500 text-xs rounded-lg hover:bg-slate-200 hover:text-slate-800 transition-colors"
                          >
                            {s}
                          </button>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
              )}
            </div>
          ))}

        {loading && (
          <div className="animate-fadeIn flex gap-3">
            <div className={`p-1.5 rounded-lg ${agentInfo.bg}`}>
              <AgentIcon size={16} className={agentInfo.color} />
            </div>
            <div className="bg-white border border-slate-200 shadow-sm rounded-2xl px-4 py-3">
              <div className="flex items-center gap-1.5">
                <div className="w-1.5 h-1.5 rounded-full bg-medical-400 animate-bounce" style={{ animationDelay: '0ms' }} />
                <div className="w-1.5 h-1.5 rounded-full bg-medical-400 animate-bounce" style={{ animationDelay: '150ms' }} />
                <div className="w-1.5 h-1.5 rounded-full bg-medical-400 animate-bounce" style={{ animationDelay: '300ms' }} />
              </div>
            </div>
          </div>
        )}
      </div>

      {activeSuggestions.length > 0 && !loading && (
        <div className="flex flex-wrap gap-1.5 mb-3">
          {activeSuggestions.map((s, i) => (
            <button
              key={i}
              onClick={() => handleSuggestionClick(s)}
              className="px-2.5 py-1 bg-slate-50 text-slate-500 text-xs rounded-lg hover:bg-slate-200 hover:text-slate-800 transition-colors"
            >
              {s}
            </button>
          ))}
        </div>
      )}

      <div className="flex gap-2 pt-2 border-t border-slate-200">
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && !loading && handleSend()}
          placeholder="输入你的问题..."
          className="flex-1 px-4 py-3 bg-white border border-slate-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-medical-500/30 text-sm"
        />
        <button
          onClick={handleSend}
          disabled={!input.trim() || loading}
          className="px-4 py-3 bg-medical-600 text-white rounded-xl hover:bg-medical-500 disabled:opacity-50 disabled:cursor-not-allowed transition-colors shadow-sm"
        >
          <Send size={18} />
        </button>
      </div>
    </div>
  );
}
