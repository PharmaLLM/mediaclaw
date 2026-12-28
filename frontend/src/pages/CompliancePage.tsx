import { Shield, AlertTriangle, CheckCircle, FileText } from 'lucide-react';
import { complianceAPI } from '../services/api';
import StatCard from '../components/StatCard';
import StatusBadge from '../components/StatusBadge';
import ComplianceChecker from '../components/ComplianceChecker';
import { PageHeading } from '../editorial/Workspace';

const stats = { totalChecks: 12, passedCount: 10, failedCount: 2, avgScore: 92 };
const history = [
      { id: 1, content: '高血压预防科普文章', platform: '微信公众号', passed: true, date: '2026-05-10' },
      { id: 2, content: '糖尿病饮食指南', platform: '抖音', passed: false, date: '2026-05-09' },
      { id: 3, content: '心血管健康讲座', platform: '小红书', passed: true, date: '2026-05-08' },
    ];

export default function CompliancePage() {
  return (
    <div className="space-y-4">
      <PageHeading title="合规检查" description="发布前检测医药内容是否符合广告法和药品管理要求。" />
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <StatCard title="审核总数" value={stats.totalChecks} icon={FileText} color="text-medical-600" bgColor="bg-medical-50" />
        <StatCard title="通过率" value={`${((stats.passedCount / stats.totalChecks) * 100).toFixed(0)}%`} icon={CheckCircle} color="text-health-600" bgColor="bg-health-50" />
        <StatCard title="违规数" value={stats.failedCount} icon={AlertTriangle} color="text-alert-600" bgColor="bg-alert-50" />
        <StatCard title="平均得分" value={stats.avgScore} icon={Shield} color="text-warning-600" bgColor="bg-warning-50" />
      </div>

      <ComplianceChecker onCheck={(content) => complianceAPI.check(content)} />

      {history.length > 0 && (
        <div className="bg-white backdrop-blur rounded-xl border border-slate-200 p-4">
          <h3 className="text-sm font-semibold text-slate-800 mb-3 flex items-center gap-2">
            <FileText size={16} className="text-medical-600" />
            审核历史
          </h3>
          <div className="space-y-2">
            {history.map((item) => (
              <div key={item.id} className="flex items-center justify-between p-3 bg-slate-50 rounded-lg">
                <div>
                  <p className="text-sm text-slate-900">{item.content}</p>
                  <p className="text-xs text-slate-400">{item.platform} · {item.date}</p>
                </div>
                <StatusBadge status={item.passed ? 'approved' : 'rejected'} />
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
