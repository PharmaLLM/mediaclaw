import { useState } from 'react';
import { Shield, Check, Trash2 } from 'lucide-react';
import type { ComplianceResult } from '../types';

interface ComplianceCheckerProps {
  onCheck: (content: string) => Promise<ComplianceResult>;
  placeholder?: string;
}

export default function ComplianceChecker({ onCheck, placeholder }: ComplianceCheckerProps) {
  const [content, setContent] = useState('');
  const [result, setResult] = useState<ComplianceResult | null>(null);
  const [loading, setLoading] = useState(false);

  const handleCheck = async () => {
    if (!content.trim()) return;
    setLoading(true);
    try {
      const res = await onCheck(content);
      setResult(res);
    } catch (error) {
      console.error('Compliance check failed:', error);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="p-4 bg-slate-50 rounded-lg">
        <div className="flex items-center gap-2 mb-3">
          <Shield size={18} className="text-warning-600" />
          <h3 className="text-sm font-semibold text-slate-900">医药内容合规预审</h3>
        </div>
        <p className="text-xs text-slate-500 mb-3">发布前自动检测内容是否符合广告法和药品管理法规要求</p>
        <textarea
          value={content}
          onChange={(e) => setContent(e.target.value)}
          placeholder={placeholder || '粘贴需要审核的医药内容...'}
          className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-warning-500/30 min-h-32 resize-y"
        />
        <button
          onClick={handleCheck}
          disabled={!content.trim() || loading}
          className="mt-2 w-full px-4 py-2.5 bg-warning-500 text-white text-sm font-medium rounded-lg hover:bg-warning-600 disabled:opacity-50 disabled:cursor-not-allowed transition-colors flex items-center justify-center gap-2"
        >
          {loading ? (
            <>
              <div className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
              审核中...
            </>
          ) : (
            <>
              <Shield size={16} />
              开始合规审查
            </>
          )}
        </button>
      </div>

      {result && (
        <div
          className={`animate-fadeIn p-4 rounded-lg border ${result.passed ? 'bg-health-50 border-health-200' : 'bg-alert-50 border-alert-200'}`}
        >
          <div className="flex items-center gap-2 mb-3">
            {result.passed ? (
              <Check size={18} className="text-health-600" />
            ) : (
              <Trash2 size={18} className="text-alert-600" />
            )}
            <h4 className="text-sm font-semibold text-slate-900">
              {result.passed ? '内容通过合规审查' : '内容存在合规风险'}
            </h4>
          </div>
          {result.violations && result.violations.length > 0 && (
            <div className="space-y-1 mb-3">
              <p className="text-xs text-slate-500 font-medium">违规项:</p>
              {result.violations.map((v: string, i: number) => (
                <p key={i} className="text-xs text-alert-600">• {v}</p>
              ))}
            </div>
          )}
          {result.suggestions && result.suggestions.length > 0 && (
            <div className="space-y-1">
              <p className="text-xs text-slate-500 font-medium">修改建议:</p>
              {result.suggestions.map((s: string, i: number) => (
                <p key={i} className="text-xs text-yellow-400">• {s}</p>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
