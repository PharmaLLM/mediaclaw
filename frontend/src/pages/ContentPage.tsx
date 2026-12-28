import { useState, useEffect } from 'react';
import { Lightbulb, FileText, Calendar, Plus, Video, Image, Type, Sparkles, TrendingUp, Copy, Check, Trash2, Star, Zap, Shield } from 'lucide-react';
import { useAppStore } from '../store';
import { contentFactoryAPI, hookGeneratorAPI, complianceAPI } from '../services/api';
import { PLATFORMS } from '../constants/platforms';
import StatCard from '../components/StatCard';
import StatusBadge from '../components/StatusBadge';
import EmptyState from '../components/EmptyState';
import ComplianceChecker from '../components/ComplianceChecker';
import { PageHeading } from '../editorial/Workspace';
import type { ContentTopic, ContentScript, ContentCalendarEvent, HookVariant, TrendKeyword } from '../types';

const TONES = [
  { id: 'professional', label: '专业', desc: '权威可信' },
  { id: 'warm', label: '温和', desc: '关怀体贴' },
  { id: 'urgent', label: '紧迫', desc: '健康警示' },
  { id: 'educational', label: '科普', desc: '通俗易懂' },
  { id: 'inspirational', label: '励志', desc: '激发行动' },
  { id: 'curiosity', label: '好奇', desc: '制造悬念' },
];

export default function ContentPage() {
  const { activeTabs, setActiveTab, addToast } = useAppStore();
  const activeTab = activeTabs['content'] || 'topics';

  const [topics, setTopics] = useState<ContentTopic[]>([]);
  const [scripts, setScripts] = useState<ContentScript[]>([]);
  const [calendar, setCalendar] = useState<ContentCalendarEvent[]>([]);
  const [stats, setStats] = useState({ total_topics: 0, total_scripts: 0, published_count: 0, scheduled_count: 0 });
  const [newTopic, setNewTopic] = useState('');
  const [scriptTopic, setScriptTopic] = useState('');
  const [newScriptTitle, setNewScriptTitle] = useState('');
  const [newScriptContent, setNewScriptContent] = useState('');
  const [showNewTopic, setShowNewTopic] = useState(false);
  const [showNewScript, setShowNewScript] = useState(false);

  const [hooks, setHooks] = useState<HookVariant[]>([]);
  const [hookTopic, setHookTopic] = useState('');
  const [hookPlatform, setHookPlatform] = useState('wechat');
  const [hookTone, setHookTone] = useState('professional');
  const [hookNumVariants, setHookNumVariants] = useState(5);
  const [hookUseTrend, setHookUseTrend] = useState(true);
  const [isGenerating, setIsGenerating] = useState(false);
  const [trendKeywords, setTrendKeywords] = useState<TrendKeyword[]>([]);
  const [hookStats, setHookStats] = useState({ total_hooks: 0, draft_hooks: 0, selected_hooks: 0 });
  const [copiedHookId, setCopiedHookId] = useState<number | null>(null);

  useEffect(() => {
    let hasError = false;
    Promise.all([
      contentFactoryAPI.getTopics().catch((err) => { console.error('Failed to load topics:', err); hasError = true; return []; }),
      contentFactoryAPI.getScripts().catch((err) => { console.error('Failed to load scripts:', err); hasError = true; return []; }),
      contentFactoryAPI.getCalendar().catch((err) => { console.error('Failed to load calendar:', err); hasError = true; return []; }),
      contentFactoryAPI.getStats().catch((err) => { console.error('Failed to load stats:', err); hasError = true; return { total_topics: 0, total_scripts: 0, published_count: 0, scheduled_count: 0 }; }),
      hookGeneratorAPI.getHooks().catch((err) => { console.error('Failed to load hooks:', err); hasError = true; return []; }),
      hookGeneratorAPI.getStats().catch((err) => { console.error('Failed to load hook stats:', err); hasError = true; return { total_hooks: 0, draft_hooks: 0, selected_hooks: 0 }; }),
      hookGeneratorAPI.getTrends().catch((err) => { console.error('Failed to load trends:', err); hasError = true; return []; }),
    ]).then(([t, s, c, st, h, hs, tk]) => {
      setTopics(t);
      setScripts(s);
      setCalendar(c);
      setStats(st);
      setHooks(h);
      setHookStats(hs);
      setTrendKeywords(tk);
      if (hasError) {
        addToast({ type: 'alert', title: '数据加载异常', message: '部分数据加载失败，请刷新重试' });
      }
    });
  }, [addToast]);

  const handleAddTopic = () => {
    if (!newTopic.trim()) return;
    contentFactoryAPI.addTopic(newTopic).then(() => {
      setNewTopic('');
      setShowNewTopic(false);
      contentFactoryAPI.getTopics().then(setTopics);
    }).catch((err) => {
      console.error('Failed to add topic:', err);
      addToast({ type: 'alert', title: '添加选题失败', message: '选题添加出错，请重试' });
      setShowNewTopic(false);
    });
  };

  const handleAddScript = () => {
    if (!scriptTopic || !newScriptTitle.trim() || !newScriptContent.trim()) return;
    contentFactoryAPI.addScript(Number(scriptTopic), newScriptTitle, newScriptContent).then(() => {
      setNewScriptTitle('');
      setNewScriptContent('');
      setShowNewScript(false);
      contentFactoryAPI.getScripts().then(setScripts);
    }).catch((err) => {
      console.error('Failed to add script:', err);
      addToast({ type: 'alert', title: '创建脚本失败', message: '脚本创建出错，请重试' });
      setShowNewScript(false);
    });
  };

  const handleGenerateHooks = async () => {
    if (!hookTopic.trim()) return;
    setIsGenerating(true);
    try {
      const result = await hookGeneratorAPI.generate(hookTopic, hookPlatform, hookTone, hookNumVariants, hookUseTrend);
      if (result.status === 'ok') {
        let parsed: Partial<HookVariant>[] = [];
        try {
          const jsonMatch = result.hooks_raw.match(/\[[\s\S]*\]/);
          if (jsonMatch) {
            parsed = JSON.parse(jsonMatch[0]);
          }
        } catch {
          parsed = result.hooks_raw.split('\n').filter((line: string) => line.trim()).map((line: string) => ({
            hook: line.trim(),
            script_starter: '',
            emotion_trigger: '',
            suitable_for: hookPlatform,
          }));
        }
        const parsedHooks = parsed.map((item, idx) => ({
          ...item,
          topic: hookTopic,
          platform: hookPlatform,
          tone: hookTone,
          variant_index: idx,
        }));
        setHooks(parsedHooks);
        hookGeneratorAPI.getStats().then(setHookStats);
      }
    } catch (error) {
      console.error('Hook generation failed:', error);
      addToast({ type: 'alert', title: 'Hook 生成失败', message: 'AI Hook 生成出错，请重试' });
    } finally {
      setIsGenerating(false);
    }
  };

  const handleSaveHook = async (hookData: HookVariant) => {
    try {
      await hookGeneratorAPI.saveHook(
        hookData.topic || hookTopic,
        hookData.hook || hookData.hook_text || '',
        hookData.platform || hookPlatform,
        hookData.tone || hookTone,
        hookData.script_starter || '',
      );
      hookGeneratorAPI.getStats().then(setHookStats);
    } catch (error) {
      console.error('Save hook failed:', error);
      addToast({ type: 'alert', title: '保存失败', message: 'Hook 保存出错，请重试' });
    }
  };

  const handleDeleteHook = async (index: number) => {
    const newHooks = [...hooks];
    newHooks.splice(index, 1);
    setHooks(newHooks);
  };

  const handleCopyHook = (text: string, hookIndex: number) => {
    navigator.clipboard.writeText(text);
    setCopiedHookId(hookIndex);
    setTimeout(() => setCopiedHookId(null), 2000);
  };

  const formatIcon = (format: string) => {
    switch (format) {
      case 'video': return <Video size={14} />;
      case 'image': return <Image size={14} />;
      default: return <Type size={14} />;
    }
  };

  const tabs = [
    { id: 'topics', label: '选题策划', icon: Lightbulb },
    { id: 'scripts', label: '脚本管理', icon: FileText },
    { id: 'hooks', label: 'Hook 生成', icon: Sparkles },
    { id: 'compliance', label: '合规预审', icon: Shield },
    { id: 'calendar', label: '发布日历', icon: Calendar },
  ];

  return (
    <div className="space-y-4">
      <PageHeading title="内容资产库" description="管理选题、脚本、Hook 和发布日历。" />
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <StatCard title="选题总数" value={stats.total_topics} icon={Lightbulb} color="text-health-600" bgColor="bg-health-50" />
        <StatCard title="脚本总数" value={stats.total_scripts} icon={FileText} color="text-medical-600" bgColor="bg-medical-50" />
        <StatCard title="已发布" value={stats.published_count} icon={Video} color="text-medical-600" bgColor="bg-medical-50" />
        <StatCard title="已排期" value={stats.scheduled_count} icon={Calendar} color="text-warning-600" bgColor="bg-warning-50" />
        <StatCard title="Hook 总数" value={hookStats.total_hooks} icon={Sparkles} color="text-medical-600" bgColor="bg-medical-50" />
      </div>

      <div className="bg-white backdrop-blur rounded-xl border border-slate-200">
        <div className="flex border-b border-slate-200 overflow-x-auto">
          {tabs.map((tab) => (
            <button
              key={tab.id}
              onClick={() => setActiveTab('content', tab.id)}
              className={`flex items-center gap-2 px-4 py-3 text-sm font-medium transition-colors whitespace-nowrap ${activeTab === tab.id ? 'text-medical-600 border-b-2 border-medical-500' : 'text-slate-500 hover:text-slate-800'}`}
            >
              <tab.icon size={16} />
              {tab.label}
            </button>
          ))}
        </div>

        <div className="p-4">
          {activeTab === 'topics' && (
            <div className="space-y-4">
              {showNewTopic && (
                <div className="animate-fadeIn flex gap-2 p-4 bg-slate-50 rounded-lg">
                  <input
                    type="text"
                    value={newTopic}
                    onChange={(e) => setNewTopic(e.target.value)}
                    placeholder="输入医药健康选题..."
                    className="flex-1 px-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-medical-500/30"
                    onKeyDown={(e) => e.key === 'Enter' && handleAddTopic()}
                  />
                  <button onClick={handleAddTopic} className="px-4 py-2 bg-brand-500 text-white text-sm font-medium rounded-lg hover:bg-brand-600 transition-colors">添加</button>
                </div>
              )}
              <button onClick={() => setShowNewTopic(!showNewTopic)} className="flex items-center gap-1 px-3 py-1.5 bg-health-50 text-health-600 text-xs font-medium rounded-lg hover:bg-health-500/20 transition-colors">
                <Plus size={14} /> 新增选题
              </button>
              {topics.length === 0 ? (
                <EmptyState title="暂无选题" description="点击新增选题开始医药内容创作" actionLabel="新增选题" onAction={() => setShowNewTopic(true)} />
              ) : (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  {topics.map((topic) => (
                    <div key={topic.id} className="p-4 border border-slate-200 rounded-lg hover:border-medical-500/30 transition-colors">
                      <p className="text-sm font-medium text-slate-900">{topic.topic}</p>
                      <div className="flex items-center gap-2 mt-2">
                        <StatusBadge status={topic.priority} variant="priority" />
                        <StatusBadge status={topic.status} />
                        <span className="text-xs text-slate-400 ml-auto">{topic.platform}</span>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {activeTab === 'scripts' && (
            <div className="space-y-4">
              {showNewScript && (
                <div className="animate-fadeIn space-y-2 p-4 bg-slate-50 rounded-lg">
                  <label className="block text-sm">关联选题
                    <select className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2" value={scriptTopic} onChange={event => setScriptTopic(event.target.value)}>
                      <option value="">请选择选题</option>
                      {topics.map(topic => <option key={topic.id} value={topic.id}>{topic.topic}</option>)}
                    </select>
                  </label>
                  <input
                    type="text"
                    value={newScriptTitle}
                    onChange={(e) => setNewScriptTitle(e.target.value)}
                    placeholder="脚本标题..."
                    className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-medical-500/30"
                  />
                  <textarea
                    value={newScriptContent}
                    onChange={(e) => setNewScriptContent(e.target.value)}
                    placeholder="医药科普内容..."
                    className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-medical-500/30 min-h-24 resize-y"
                  />
                  <div className="flex justify-end gap-2">
                    <button onClick={() => setShowNewScript(false)} className="px-4 py-2 text-sm text-slate-700 hover:text-slate-800 transition-colors">取消</button>
                    <button onClick={handleAddScript} disabled={!scriptTopic || !newScriptTitle.trim() || !newScriptContent.trim()} className="px-4 py-2 bg-brand-500 text-white text-sm font-medium rounded-lg hover:bg-brand-600 transition-colors disabled:opacity-50">创建</button>
                  </div>
                </div>
              )}
              <button onClick={() => setShowNewScript(!showNewScript)} className="flex items-center gap-1 px-3 py-1.5 bg-health-50 text-health-600 text-xs font-medium rounded-lg hover:bg-health-500/20 transition-colors">
                <Plus size={14} /> 新建脚本
              </button>
              {scripts.length === 0 ? (
                <EmptyState title="暂无脚本" description="创建医药科普内容用于发布" actionLabel="新建脚本" onAction={() => setShowNewScript(true)} />
              ) : (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  {scripts.map((script) => (
                    <div key={script.id} className="p-4 border border-slate-200 rounded-lg hover:border-success-500/30 transition-colors">
                      <div className="flex items-center gap-2">
                        <div className="p-1.5 bg-slate-100 rounded text-slate-500">{formatIcon(script.format)}</div>
                        <p className="text-sm font-medium text-slate-900">{script.title}</p>
                      </div>
                      <p className="text-xs text-slate-500 mt-2 line-clamp-2">{script.content}</p>
                      <div className="flex items-center gap-2 mt-3">
                        <StatusBadge status={script.status} />
                        <span className="text-xs text-slate-400 ml-auto">{script.platform}</span>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {activeTab === 'hooks' && (
            <div className="space-y-6">
              <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
                <div className="lg:col-span-2">
                  <div className="space-y-4 p-4 bg-slate-50 rounded-lg">
                    <div className="flex items-center gap-2 mb-2">
                      <Sparkles size={18} className="text-medical-600" />
                      <h3 className="text-sm font-semibold text-slate-900">AI Hook 生成器</h3>
                    </div>

                    <input
                      type="text"
                      value={hookTopic}
                      onChange={(e) => setHookTopic(e.target.value)}
                      placeholder="输入医药健康关键词，例如：高血压预防、糖尿病管理..."
                      className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-purple-500/30"
                      onKeyDown={(e) => e.key === 'Enter' && handleGenerateHooks()}
                    />

                    <div className="grid grid-cols-2 gap-3">
                      <div>
                        <label className="text-xs text-slate-500 mb-1 block">目标平台</label>
                        <select
                          value={hookPlatform}
                          onChange={(e) => setHookPlatform(e.target.value)}
                          className="w-full px-3 py-2 text-sm bg-slate-50 border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-purple-500/30"
                        >
                          {PLATFORMS.map(p => (
                            <option key={p.id} value={p.id}>{p.icon} {p.label}</option>
                          ))}
                        </select>
                      </div>

                      <div>
                        <label className="text-xs text-slate-500 mb-1 block">语气风格</label>
                        <select
                          value={hookTone}
                          onChange={(e) => setHookTone(e.target.value)}
                          className="w-full px-3 py-2 text-sm bg-slate-50 border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-purple-500/30"
                        >
                          {TONES.map(t => (
                            <option key={t.id} value={t.id}>{t.label} - {t.desc}</option>
                          ))}
                        </select>
                      </div>
                    </div>

                    <div className="flex items-center gap-4">
                      <div className="flex-1">
                        <label className="text-xs text-slate-500 mb-1 block">生成数量</label>
                        <input
                          type="number"
                          value={hookNumVariants}
                          onChange={(e) => setHookNumVariants(Math.min(15, Math.max(1, parseInt(e.target.value) || 5)))}
                          className="w-full px-3 py-2 text-sm bg-slate-50 border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-purple-500/30"
                          min={1}
                          max={15}
                        />
                      </div>

                      <div className="flex items-center gap-2 pt-5">
                        <input
                          type="checkbox"
                          id="useTrend"
                          checked={hookUseTrend}
                          onChange={(e) => setHookUseTrend(e.target.checked)}
                          className="rounded bg-slate-50 border-slate-200 text-purple-500 focus:ring-purple-500/30"
                        />
                        <label htmlFor="useTrend" className="text-xs text-slate-700 flex items-center gap-1">
                          <TrendingUp size={12} /> 使用健康趋势数据
                        </label>
                      </div>
                    </div>

                    <button
                      onClick={handleGenerateHooks}
                      disabled={!hookTopic.trim() || isGenerating}
                      className="w-full px-4 py-2.5 bg-purple-500 text-white text-sm font-medium rounded-lg hover:bg-purple-600 disabled:opacity-50 disabled:cursor-not-allowed transition-colors flex items-center justify-center gap-2"
                    >
                      {isGenerating ? (
                        <>
                          <div className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                          生成中...
                        </>
                      ) : (
                        <>
                          <Sparkles size={16} />
                          生成 Hook
                        </>
                      )}
                    </button>
                  </div>
                </div>

                <div>
                  {trendKeywords.length > 0 && (
                    <div className="p-4 bg-slate-50 rounded-lg">
                      <div className="flex items-center gap-2 mb-3">
                        <TrendingUp size={16} className="text-medical-600" />
                        <h3 className="text-xs font-semibold text-slate-800">当前健康热点</h3>
                      </div>
                      <div className="space-y-2 max-h-64 overflow-y-auto">
                        {trendKeywords.map((kw, idx) => (
                          <div key={idx} className="flex items-center justify-between text-xs p-2 bg-slate-50 rounded">
                            <span className="text-slate-700">{kw.keyword}</span>
                            <div className="flex items-center gap-1">
                              <span className={`px-1.5 py-0.5 rounded text-[10px] ${kw.trend_direction === 'up' ? 'bg-health-50 text-health-600' : kw.trend_direction === 'down' ? 'bg-alert-50 text-alert-600' : 'bg-slate-200 text-slate-500'}`}>
                                {kw.trend_direction === 'up' ? '↑' : kw.trend_direction === 'down' ? '↓' : '→'}
                              </span>
                              <span className="text-slate-400">{kw.search_volume}</span>
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              </div>

              {hooks.length === 0 ? (
                <EmptyState
                  title="暂无 Hook"
                  description="输入健康主题并选择平台和语气，AI 将为你生成高吸引力的内容钩子"
                />
              ) : (
                <div className="space-y-3">
                  <div className="flex items-center gap-2 text-sm text-slate-500">
                    <Zap size={14} className="text-medical-600" />
                    已生成 {hooks.length} 个 Hook 变体
                    <span className="text-xs text-slate-400 ml-2">(平台: {hookPlatform}, 语气: {hookTone})</span>
                  </div>

                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                    {hooks.map((hook, idx) => (
                      <div
                        key={idx}
                        className="animate-fadeIn p-4 border border-slate-200 rounded-lg hover:border-purple-500/30 transition-colors group"
                      >
                        <div className="flex items-start justify-between gap-2">
                          <div className="flex-1 min-w-0">
                            <div className="flex items-center gap-2 mb-2">
                              <span className="flex items-center justify-center w-5 h-5 bg-medical-50 text-medical-600 text-xs rounded-full font-medium">
                                {idx + 1}
                              </span>
                              <p className="text-sm font-semibold text-slate-900 truncate">{hook.hook}</p>
                            </div>

                            {hook.script_starter && (
                              <div className="mt-2 p-2 bg-slate-50 rounded text-xs text-slate-500 line-clamp-3">
                                <span className="text-[10px] uppercase text-slate-400 font-semibold">开头引导:</span>
                                <p className="mt-1">{hook.script_starter}</p>
                              </div>
                            )}

                            <div className="flex items-center gap-2 mt-2">
                              {hook.emotion_trigger && (
                                <span className="px-2 py-0.5 bg-alert-50 text-alert-600 text-[10px] rounded-full">
                                  {hook.emotion_trigger}
                                </span>
                              )}
                              {hook.suitable_for && (
                                <span className="px-2 py-0.5 bg-medical-50 text-medical-600 text-[10px] rounded-full">
                                  {hook.suitable_for}
                                </span>
                              )}
                            </div>
                          </div>

                          <div className="flex items-center gap-1 opacity-0 group-hover:opacity-100 transition-opacity">
                            <button
                              onClick={() => handleCopyHook(hook.hook || hook.hook_text || '', idx)}
                              className="p-1.5 hover:bg-slate-200 rounded text-slate-500 hover:text-slate-800 transition-colors"
                              title="复制 Hook"
                            >
                              {copiedHookId === idx ? <Check size={14} className="text-health-600" /> : <Copy size={14} />}
                            </button>
                            <button
                              onClick={() => handleSaveHook(hook)}
                              className="p-1.5 hover:bg-slate-200 rounded text-slate-500 hover:text-yellow-400 transition-colors"
                              title="保存 Hook"
                            >
                              <Star size={14} />
                            </button>
                            <button
                              onClick={() => handleDeleteHook(idx)}
                              className="p-1.5 hover:bg-slate-200 rounded text-slate-500 hover:text-alert-600 transition-colors"
                              title="删除"
                            >
                              <Trash2 size={14} />
                            </button>
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}

          {activeTab === 'compliance' && (
            <ComplianceChecker onCheck={(content) => complianceAPI.check(content)} />
          )}

          {activeTab === 'calendar' && (
            <div className="space-y-3">
              {calendar.length === 0 ? (
                <EmptyState title="暂无排期" description="将内容添加到发布日历进行排期" />
              ) : (
                calendar.map((event) => (
                  <div key={event.id} className="flex items-center gap-4 p-4 border border-slate-200 rounded-lg">
                    <div className="p-2 bg-medical-50 rounded-lg">
                      <Calendar size={16} className="text-medical-600" />
                    </div>
                    <div className="flex-1">
                      <p className="text-sm font-medium text-slate-900">脚本 #{event.script_id}</p>
                      <p className="text-xs text-slate-500">{event.platform}</p>
                    </div>
                    <StatusBadge status={event.status} />
                    <span className="text-xs text-slate-400">{new Date(event.scheduled_at).toLocaleDateString()}</span>
                  </div>
                ))
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
