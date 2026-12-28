import { useState } from 'react';
import { Lightbulb, FileText, TrendingUp, ArrowRight, Zap, CheckCircle, AlertTriangle, Clock, Copy } from 'lucide-react';
import { contentIntelligenceAPI } from '../services/api';
import MarkdownRenderer from '../components/MarkdownRenderer';
import { PageHeading } from '../editorial/Workspace';

type Topic = { title: string; description: string; confidence: number; content_type: string; platforms?: string[]; rationale: string };
type GeneratedContent = { content: string; platform: string; quality_feedback?: string; quality_score?: number; style: string; word_count: number };
type EstimateKey = 'estimated_views' | 'estimated_likes' | 'estimated_comments' | 'estimated_shares';
type Prediction = Partial<Record<EstimateKey, { min: number; max: number; most_likely: number }>> & { confidence: number; predicted_engagement_rate: number; optimization_suggestions?: string[] };
type PipelineResult = { status: string; duration_seconds?: number; steps?: Record<string, { status: string }>; contents?: GeneratedContent[] };
type SetText = (value: string) => void;
type SetNumber = (value: number) => void;
type RunAction = () => void;

export default function AIContentPage() {
  const [activeTab, setActiveTab] = useState<'recommend' | 'generate' | 'predict' | 'pipeline'>('recommend');
  const [topics, setTopics] = useState<Topic[]>([]);
  const [generatedContent, setGeneratedContent] = useState<GeneratedContent[]>([]);
  const [prediction, setPrediction] = useState<Prediction | null>(null);
  const [pipelineResult, setPipelineResult] = useState<PipelineResult | null>(null);
  const [loading, setLoading] = useState(false);

  // 选题推荐参数
  const [productContext, setProductContext] = useState('');
  const [platformFilter, setPlatformFilter] = useState('');
  const [topicLimit, setTopicLimit] = useState(10);

  // 内容生成参数
  const [selectedTopic, setSelectedTopic] = useState('');
  const [contentStyle, setContentStyle] = useState('patient_education');
  const [targetPlatform, setTargetPlatform] = useState('抖音');
  const [wordCount, setWordCount] = useState(300);

  // 效果预测参数
  const [predictTitle, setPredictTitle] = useState('');
  const [predictContent, setPredictContent] = useState('');
  const [predictPlatform, setPredictPlatform] = useState('抖音');

  // 流水线参数
  const [pipelineTopic, setPipelineTopic] = useState('');
  const [pipelineStyle, setPipelineStyle] = useState('patient_education');
  const [pipelinePlatforms, setPipelinePlatforms] = useState('抖音,小红书,视频号');

  const tabs = [
    { id: 'recommend' as const, label: 'AI 选题推荐', icon: Lightbulb },
    { id: 'generate' as const, label: '智能内容生成', icon: FileText },
    { id: 'predict' as const, label: '效果预测', icon: TrendingUp },
    { id: 'pipeline' as const, label: '批量流水线', icon: Zap },
  ];



  // 选题推荐
  const handleRecommendTopics = async () => {
    setLoading(true);
    try {
      const data = await contentIntelligenceAPI.recommendTopics({
        product_context: productContext,
        platform: platformFilter,
        limit: topicLimit,
        force_refresh: false,
      });
      setTopics(data?.data || []);
    } catch (error) {
      console.error('Failed to recommend topics:', error);
    } finally {
      setLoading(false);
    }
  };

  // 内容生成
  const handleGenerateContent = async () => {
    if (!selectedTopic) return;
    setLoading(true);
    try {
      const data = await contentIntelligenceAPI.generateContent({
        topic: selectedTopic,
        style: contentStyle,
        platform: targetPlatform,
        word_count: wordCount,
        extra_context: '',
      });
      if (data?.data) {
        setGeneratedContent([data.data, ...generatedContent]);
      }
    } catch (error) {
      console.error('Failed to generate content:', error);
    } finally {
      setLoading(false);
    }
  };

  // 多平台生成
  const handleGenerateMultiPlatform = async () => {
    if (!selectedTopic) return;
    setLoading(true);
    try {
      const data = await contentIntelligenceAPI.generateMultiPlatform(selectedTopic, contentStyle);
      if (data?.data) {
        setGeneratedContent([...data.data, ...generatedContent]);
      }
    } catch (error) {
      console.error('Failed to generate multi-platform content:', error);
    } finally {
      setLoading(false);
    }
  };

  // 效果预测
  const handlePredictEffect = async () => {
    if (!predictTitle || !predictContent) return;
    setLoading(true);
    try {
      const data = await contentIntelligenceAPI.predictEffect({
        title: predictTitle,
        content: predictContent,
        platform: predictPlatform,
        content_type: contentStyle,
      });
      setPrediction(data?.data);
    } catch (error) {
      console.error('Failed to predict effect:', error);
    } finally {
      setLoading(false);
    }
  };

  // 批量流水线
  const handleRunPipeline = async () => {
    if (!pipelineTopic) return;
    setLoading(true);
    try {
      const data = await contentIntelligenceAPI.runPipeline({
        topic: pipelineTopic,
        style: pipelineStyle,
        platforms: pipelinePlatforms,
        run_compliance_check: true,
        run_effect_prediction: true,
      });
      setPipelineResult(data?.data);
    } catch (error) {
      console.error('Failed to run pipeline:', error);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeading title="智能内容" description="AI 选题推荐、智能生成、效果预测、批量生产" />

      {/* Tabs */}
      <div className="bg-white rounded-xl border border-slate-200/60 shadow-sm overflow-hidden">
        <div className="flex border-b border-slate-100 overflow-x-auto">
          {tabs.map((tab) => {
            const Icon = tab.icon;
            return (
              <button
                key={tab.id}
                onClick={() => setActiveTab(tab.id)}
                className={`flex items-center gap-2 px-4 py-3 text-sm font-medium whitespace-nowrap transition-colors ${
                  activeTab === tab.id
                    ? 'text-medical-600 border-b-2 border-medical-500 bg-medical-50/50'
                    : 'text-slate-500 hover:text-slate-700 hover:bg-slate-50'
                }`}
              >
                <Icon size={16} />
                {tab.label}
              </button>
            );
          })}
        </div>

        <div className="p-6">
          {activeTab === 'recommend' && (
            <RecommendTab
              topics={topics}
              productContext={productContext}
              setProductContext={setProductContext}
              platformFilter={platformFilter}
              setPlatformFilter={setPlatformFilter}
              topicLimit={topicLimit}
              setTopicLimit={setTopicLimit}
              onRecommend={handleRecommendTopics}
              loading={loading}
            />
          )}
          {activeTab === 'generate' && (
            <GenerateTab
              selectedTopic={selectedTopic}
              setSelectedTopic={setSelectedTopic}
              contentStyle={contentStyle}
              setContentStyle={setContentStyle}
              targetPlatform={targetPlatform}
              setTargetPlatform={setTargetPlatform}
              wordCount={wordCount}
              setWordCount={setWordCount}
              generatedContent={generatedContent}
              onGenerate={handleGenerateContent}
              onGenerateMulti={handleGenerateMultiPlatform}
              loading={loading}
            />
          )}
          {activeTab === 'predict' && (
            <PredictTab
              predictTitle={predictTitle}
              setPredictTitle={setPredictTitle}
              predictContent={predictContent}
              setPredictContent={setPredictContent}
              predictPlatform={predictPlatform}
              setPredictPlatform={setPredictPlatform}
              prediction={prediction}
              onPredict={handlePredictEffect}
              loading={loading}
            />
          )}
          {activeTab === 'pipeline' && (
            <PipelineTab
              pipelineTopic={pipelineTopic}
              setPipelineTopic={setPipelineTopic}
              pipelineStyle={pipelineStyle}
              setPipelineStyle={setPipelineStyle}
              pipelinePlatforms={pipelinePlatforms}
              setPipelinePlatforms={setPipelinePlatforms}
              pipelineResult={pipelineResult}
              onRun={handleRunPipeline}
              loading={loading}
            />
          )}
        </div>
      </div>
    </div>
  );
}

function RecommendTab({ topics, productContext, setProductContext, platformFilter, setPlatformFilter, topicLimit, setTopicLimit, onRecommend, loading }: { topics: Topic[]; productContext: string; setProductContext: SetText; platformFilter: string; setPlatformFilter: SetText; topicLimit: number; setTopicLimit: SetNumber; onRecommend: RunAction; loading: boolean }) {
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap gap-4">
        <div className="flex-1 min-w-[200px]">
          <label className="block text-sm font-medium text-slate-700 mb-1">产品信息</label>
          <input
            type="text"
            value={productContext}
            onChange={(e) => setProductContext(e.target.value)}
            placeholder="OTC 品种、适应症、目标受众等"
            className="w-full px-3 py-2 border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-medical-500"
          />
        </div>
        <div className="w-40">
          <label className="block text-sm font-medium text-slate-700 mb-1">指定平台</label>
          <input
            type="text"
            value={platformFilter}
            onChange={(e) => setPlatformFilter(e.target.value)}
            placeholder="留空=全平台"
            className="w-full px-3 py-2 border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-medical-500"
          />
        </div>
        <div className="w-24">
          <label className="block text-sm font-medium text-slate-700 mb-1">推荐数量</label>
          <input
            type="number"
            value={topicLimit}
            onChange={(e) => setTopicLimit(Number(e.target.value))}
            className="w-full px-3 py-2 border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-medical-500"
          />
        </div>
        <div className="flex items-end">
          <button
            onClick={onRecommend}
            disabled={loading}
            className="px-6 py-2 bg-medical-500 text-white rounded-lg hover:bg-medical-600 disabled:opacity-50 transition-colors font-medium flex items-center gap-2"
          >
            <Lightbulb size={16} />
            {loading ? '生成中...' : 'AI 推荐'}
          </button>
        </div>
      </div>

      {topics.length > 0 && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {topics.map((topic, idx: number) => (
            <div key={idx} className="bg-white border border-slate-200 rounded-lg p-4 hover:shadow-md transition-shadow">
              <div className="flex items-start justify-between mb-2">
                <h3 className="font-semibold text-slate-900">{topic.title}</h3>
                <span className={`px-2 py-0.5 rounded text-xs font-medium ${
                  topic.confidence > 0.7 ? 'bg-green-100 text-green-700' :
                  topic.confidence > 0.5 ? 'bg-blue-100 text-blue-700' :
                  'bg-slate-100 text-slate-600'
                }`}>
                  {(topic.confidence * 100).toFixed(0)}%
                </span>
              </div>
              <p className="text-sm text-slate-600 mb-3">{topic.description}</p>
              <div className="flex flex-wrap gap-2 mb-2">
                <span className="px-2 py-0.5 bg-medical-50 text-medical-600 rounded text-xs">{topic.content_type}</span>
                {topic.platforms?.map((p: string) => (
                  <span key={p} className="px-2 py-0.5 bg-slate-100 text-slate-600 rounded text-xs">{p}</span>
                ))}
              </div>
              <p className="text-xs text-slate-500">理由：{topic.rationale}</p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

function GenerateTab({ selectedTopic, setSelectedTopic, contentStyle, setContentStyle, targetPlatform, setTargetPlatform, wordCount, setWordCount, generatedContent, onGenerate, onGenerateMulti, loading }: { selectedTopic: string; setSelectedTopic: SetText; contentStyle: string; setContentStyle: SetText; targetPlatform: string; setTargetPlatform: SetText; wordCount: number; setWordCount: SetNumber; generatedContent: GeneratedContent[]; onGenerate: RunAction; onGenerateMulti: RunAction; loading: boolean }) {
  return (
    <div className="space-y-6">
      <div className="space-y-4">
        <div>
          <label className="block text-sm font-medium text-slate-700 mb-1">选题/主题</label>
          <input
            type="text"
            value={selectedTopic}
            onChange={(e) => setSelectedTopic(e.target.value)}
            placeholder="输入选题或从推荐中选取"
            className="w-full px-3 py-2 border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-medical-500"
          />
        </div>
        <div className="flex flex-wrap gap-4">
          <div className="flex-1 min-w-[150px]">
            <label className="block text-sm font-medium text-slate-700 mb-1">内容风格</label>
            <select
              value={contentStyle}
              onChange={(e) => setContentStyle(e.target.value)}
              className="w-full px-3 py-2 border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-medical-500"
            >
              <option value="patient_education">患者教育</option>
              <option value="doctor_academic">医生学术</option>
              <option value="marketing_seed">营销种草</option>
              <option value="seasonal_health">节气健康</option>
              <option value="hot_topic">热点借势</option>
            </select>
          </div>
          <div className="w-32">
            <label className="block text-sm font-medium text-slate-700 mb-1">目标平台</label>
            <select
              value={targetPlatform}
              onChange={(e) => setTargetPlatform(e.target.value)}
              className="w-full px-3 py-2 border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-medical-500"
            >
              <option value="抖音">抖音</option>
              <option value="小红书">小红书</option>
              <option value="视频号">视频号</option>
              <option value="B站">B站</option>
              <option value="公众号">公众号</option>
            </select>
          </div>
          <div className="w-24">
            <label className="block text-sm font-medium text-slate-700 mb-1">字数</label>
            <input
              type="number"
              value={wordCount}
              onChange={(e) => setWordCount(Number(e.target.value))}
              className="w-full px-3 py-2 border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-medical-500"
            />
          </div>
        </div>
        <div className="flex gap-3">
          <button
            onClick={onGenerate}
            disabled={loading || !selectedTopic}
            className="px-6 py-2 bg-medical-500 text-white rounded-lg hover:bg-medical-600 disabled:opacity-50 transition-colors font-medium flex items-center gap-2"
          >
            <FileText size={16} />
            {loading ? '生成中...' : '生成内容'}
          </button>
          <button
            onClick={onGenerateMulti}
            disabled={loading || !selectedTopic}
            className="px-6 py-2 bg-purple-500 text-white rounded-lg hover:bg-purple-600 disabled:opacity-50 transition-colors font-medium flex items-center gap-2"
          >
            <Copy size={16} />
            多平台适配生成
          </button>
        </div>
      </div>

      {generatedContent.length > 0 && (
        <div className="space-y-4">
          <h3 className="font-semibold text-slate-900">已生成内容</h3>
          {generatedContent.map((content, idx: number) => (
            <div key={idx} className="bg-white border border-slate-200 rounded-lg p-4">
              <div className="flex items-center justify-between mb-2">
                <div className="flex items-center gap-2">
                  <span className="px-2 py-0.5 bg-medical-50 text-medical-600 rounded text-xs font-medium">{content.platform}</span>
                  <span className="px-2 py-0.5 bg-slate-100 text-slate-600 rounded text-xs">{content.style}</span>
                  {content.quality_score && (
                    <span className={`px-2 py-0.5 rounded text-xs font-medium ${
                      content.quality_score > 0.7 ? 'bg-green-100 text-green-700' :
                      content.quality_score > 0.5 ? 'bg-blue-100 text-blue-700' :
                      'bg-amber-100 text-amber-700'
                    }`}>
                      质量 {(content.quality_score * 100).toFixed(0)}%
                    </span>
                  )}
                </div>
                <span className="text-xs text-slate-500">{content.word_count} 字</span>
              </div>
              <div className="bg-slate-50 rounded p-3 max-h-64 overflow-y-auto">
                <MarkdownRenderer content={content.content} />
              </div>
              {content.quality_feedback && (
                <p className="text-xs text-slate-500 mt-2">评估：{content.quality_feedback}</p>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

function PredictTab({ predictTitle, setPredictTitle, predictContent, setPredictContent, predictPlatform, setPredictPlatform, prediction, onPredict, loading }: { predictTitle: string; setPredictTitle: SetText; predictContent: string; setPredictContent: SetText; predictPlatform: string; setPredictPlatform: SetText; prediction: Prediction | null; onPredict: RunAction; loading: boolean }) {
  return (
    <div className="space-y-6">
      <div className="space-y-4">
        <div>
          <label className="block text-sm font-medium text-slate-700 mb-1">标题</label>
          <input
            type="text"
            value={predictTitle}
            onChange={(e) => setPredictTitle(e.target.value)}
            placeholder="输入内容标题"
            className="w-full px-3 py-2 border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-medical-500"
          />
        </div>
        <div>
          <label className="block text-sm font-medium text-slate-700 mb-1">正文</label>
          <textarea
            value={predictContent}
            onChange={(e) => setPredictContent(e.target.value)}
            rows={4}
            placeholder="输入内容正文"
            className="w-full px-3 py-2 border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-medical-500"
          />
        </div>
        <div className="w-32">
          <label className="block text-sm font-medium text-slate-700 mb-1">目标平台</label>
          <select
            value={predictPlatform}
            onChange={(e) => setPredictPlatform(e.target.value)}
            className="w-full px-3 py-2 border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-medical-500"
          >
            <option value="抖音">抖音</option>
            <option value="小红书">小红书</option>
            <option value="视频号">视频号</option>
            <option value="B站">B站</option>
            <option value="公众号">公众号</option>
          </select>
        </div>
        <button
          onClick={onPredict}
          disabled={loading || !predictTitle || !predictContent}
          className="px-6 py-2 bg-blue-500 text-white rounded-lg hover:bg-blue-600 disabled:opacity-50 transition-colors font-medium flex items-center gap-2"
        >
          <TrendingUp size={16} />
          {loading ? '预测中...' : '预测效果'}
        </button>
      </div>

      {prediction && (
        <div className="space-y-4">
          <h3 className="font-semibold text-slate-900">预测结果</h3>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            {(['estimated_views', 'estimated_likes', 'estimated_comments', 'estimated_shares'] as const).map((key) => {
              const data = prediction[key];
              if (!data) return null;
              const label = key.replace('estimated_', '').replace(/_/g, ' ');
              return (
                <div key={key} className="bg-white border border-slate-200 rounded-lg p-4">
                  <p className="text-sm text-slate-500 mb-1 capitalize">{label}</p>
                  <p className="text-2xl font-bold text-slate-900">{data.most_likely}</p>
                  <p className="text-xs text-slate-500">{data.min} - {data.max}</p>
                </div>
              );
            })}
          </div>
          {prediction.predicted_engagement_rate && (
            <div className="bg-blue-50 rounded-lg p-4">
              <p className="text-sm font-medium text-blue-700">预期互动率：{(prediction.predicted_engagement_rate * 100).toFixed(1)}%</p>
              <p className="text-sm text-blue-600">置信度：{(prediction.confidence * 100).toFixed(0)}%</p>
            </div>
          )}
          {prediction.optimization_suggestions && (
            <div className="space-y-2">
              <p className="text-sm font-medium text-slate-700">优化建议：</p>
              {prediction.optimization_suggestions.map((s: string, i: number) => (
                <p key={i} className="text-sm text-slate-600 flex items-start gap-2">
                  <ArrowRight size={14} className="text-slate-400 mt-0.5" />
                  {s}
                </p>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

function PipelineTab({ pipelineTopic, setPipelineTopic, pipelineStyle, setPipelineStyle, pipelinePlatforms, setPipelinePlatforms, pipelineResult, onRun, loading }: { pipelineTopic: string; setPipelineTopic: SetText; pipelineStyle: string; setPipelineStyle: SetText; pipelinePlatforms: string; setPipelinePlatforms: SetText; pipelineResult: PipelineResult | null; onRun: RunAction; loading: boolean }) {
  return (
    <div className="space-y-6">
      <div className="space-y-4">
        <div>
          <label className="block text-sm font-medium text-slate-700 mb-1">选题</label>
          <input
            type="text"
            value={pipelineTopic}
            onChange={(e) => setPipelineTopic(e.target.value)}
            placeholder="输入选题"
            className="w-full px-3 py-2 border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-medical-500"
          />
        </div>
        <div className="flex flex-wrap gap-4">
          <div className="flex-1 min-w-[150px]">
            <label className="block text-sm font-medium text-slate-700 mb-1">内容风格</label>
            <select
              value={pipelineStyle}
              onChange={(e) => setPipelineStyle(e.target.value)}
              className="w-full px-3 py-2 border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-medical-500"
            >
              <option value="patient_education">患者教育</option>
              <option value="doctor_academic">医生学术</option>
              <option value="marketing_seed">营销种草</option>
              <option value="seasonal_health">节气健康</option>
              <option value="hot_topic">热点借势</option>
            </select>
          </div>
          <div className="flex-1 min-w-[200px]">
            <label className="block text-sm font-medium text-slate-700 mb-1">目标平台（逗号分隔）</label>
            <input
              type="text"
              value={pipelinePlatforms}
              onChange={(e) => setPipelinePlatforms(e.target.value)}
              className="w-full px-3 py-2 border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-medical-500"
            />
          </div>
        </div>
        <button
          onClick={onRun}
          disabled={loading || !pipelineTopic}
          className="px-6 py-2 bg-purple-500 text-white rounded-lg hover:bg-purple-600 disabled:opacity-50 transition-colors font-medium flex items-center gap-2"
        >
          <Zap size={16} />
          {loading ? '运行中...' : '运行批量流水线'}
        </button>
      </div>

      {pipelineResult && (
        <div className="space-y-4">
          <div className="flex items-center gap-2">
            <h3 className="font-semibold text-slate-900">流水线结果</h3>
            <span className={`px-2 py-0.5 rounded text-xs font-medium ${
              pipelineResult.status === 'completed' ? 'bg-green-100 text-green-700' :
              pipelineResult.status === 'running' ? 'bg-blue-100 text-blue-700' :
              'bg-red-100 text-red-700'
            }`}>
              {pipelineResult.status}
            </span>
            {pipelineResult.duration_seconds && (
              <span className="text-xs text-slate-500">耗时 {pipelineResult.duration_seconds.toFixed(1)}s</span>
            )}
          </div>

          {pipelineResult.steps && (
            <div className="space-y-2">
              {Object.entries(pipelineResult.steps).map(([step, info]) => (
                <div key={step} className="flex items-center gap-3 bg-slate-50 rounded p-3">
                  {info.status === 'completed' ? (
                    <CheckCircle size={16} className="text-green-500" />
                  ) : info.status === 'running' ? (
                    <Clock size={16} className="text-blue-500 animate-spin" />
                  ) : (
                    <AlertTriangle size={16} className="text-red-500" />
                  )}
                  <span className="text-sm font-medium text-slate-700">{step.replace(/_/g, ' ')}</span>
                  <span className="text-xs text-slate-500">{info.status}</span>
                </div>
              ))}
            </div>
          )}

          {pipelineResult.contents && pipelineResult.contents.length > 0 && (
            <div className="space-y-3">
              <p className="text-sm font-medium text-slate-700">生成内容 ({pipelineResult.contents.length} 个平台版本)</p>
              {pipelineResult.contents.map((content, idx: number) => (
                <div key={idx} className="bg-white border border-slate-200 rounded-lg p-4">
                  <div className="flex items-center gap-2 mb-2">
                    <span className="px-2 py-0.5 bg-medical-50 text-medical-600 rounded text-xs font-medium">{content.platform}</span>
                    <span className="text-xs text-slate-500">{content.word_count} 字</span>
                  </div>
                  <div className="bg-slate-50 rounded p-3 max-h-40 overflow-y-auto">
                    <MarkdownRenderer content={content.content} />
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
