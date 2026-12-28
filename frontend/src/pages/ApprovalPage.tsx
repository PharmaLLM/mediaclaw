import { useState } from 'react';
import { Feedback, PageHeading } from '../editorial/Workspace';
import { approvalAPI } from '../services/api';
import { useEditorial } from '../services/editorial';
import { riskConfig } from '../constants/risk';
import { formatRelativeTime } from '../utils/format';
import type { ApprovalItem } from '../types';

type LegacyApproval = Omit<ApprovalItem, 'status'> & {
  status: ApprovalItem['status'] | 'auto_approved' | 'timeout';
  resolved_by?: string;
  resolution_note?: string;
};

const labels: Record<LegacyApproval['status'], string> = {
  pending: '待审批', approved: '已批准', rejected: '已拒绝', auto_approved: '自动通过', timeout: '已超时',
};

export default function ApprovalPage() {
  const [view, setView] = useState<'pending' | 'history'>('pending');
  const [rejectId, setRejectId] = useState('');
  const [note, setNote] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const records = useEditorial<{ data: LegacyApproval[] }>(`/approval/${view}`);

  async function resolve(id: string, approve: boolean) {
    setBusy(true);
    setError('');
    try {
      if (approve) await approvalAPI.approve(id);
      else await approvalAPI.reject(id, note);
      setRejectId('');
      setNote('');
      records.refresh();
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return <>
    <PageHeading title="系统操作审批" description="查看历史记录和待处理的自动化操作。" />
    <div className="editorial-tabs">
      <button type="button" aria-pressed={view === 'pending'} onClick={() => setView('pending')}>待处理</button>
      <button type="button" aria-pressed={view === 'history'} onClick={() => setView('history')}>处理历史</button>
    </div>
    <Feedback error={error || records.error} retry={records.error ? records.refresh : undefined} />
    {!records.error && !records.data && <p role="status">正在加载审批…</p>}
    {!records.data?.data.length && records.data && <p className="editorial-empty">暂无审批记录</p>}
    {records.data?.data.map(item => <article className="editorial-card editorial-pad editorial-form" key={item.id}>
      <h2>{item.description}</h2>
      <p>{riskConfig[item.risk_level]?.label ?? item.risk_level} · {item.agent} · {labels[item.status]} · {formatRelativeTime(item.created_at)}</p>
      {item.resolved_by && <p>处理人 {item.resolved_by}{item.resolution_note && ` · ${item.resolution_note}`}</p>}
      {item.status === 'pending' && (rejectId === item.id
        ? <><label>拒绝理由<textarea value={note} onChange={event => setNote(event.target.value)} rows={2} /></label><div className="editorial-actions"><button className="editorial-button" onClick={() => setRejectId('')}>取消</button><button className="editorial-button primary" disabled={busy} onClick={() => void resolve(item.id, false)}>确认拒绝</button></div></>
        : <div className="editorial-actions"><button className="editorial-button primary" disabled={busy} onClick={() => void resolve(item.id, true)}>批准</button><button className="editorial-button" disabled={busy} onClick={() => { setRejectId(item.id); setNote(''); }}>拒绝</button></div>)}
    </article>)}
  </>;
}
