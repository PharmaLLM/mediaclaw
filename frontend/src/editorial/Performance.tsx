import { useState, type FormEvent } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { ArrowRight } from 'lucide-react';
import { dateTime, request, useEditorial } from '../services/editorial';
import { Feedback, PageHeading } from './Workspace';

type Metric = { report_date: string; impressions: number; clicks: number; conversions: number; source: string; recorded_by: string; updated_at: string };
type Report = { version_id: number; script_id: number; number: number; title: string; product: string; channel: string; published_at: string; samples: number; impressions: number | null; clicks: number | null; conversions: number | null; first_report: string | null; last_report: string | null; updated_at: string | null };

const number = new Intl.NumberFormat('zh-CN');

export function Performance() {
  const [params, setParams] = useSearchParams();
  const since = params.get('since') ?? '';
  const until = params.get('until') ?? '';
  const offset = Math.max(0, Number(params.get('offset')) || 0);
  const reports = useEditorial<Report[]>(`/editorial/performance?${new URLSearchParams({ offset: String(offset), ...(since ? { since } : {}), ...(until ? { until } : {}) })}`);

  function filter(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    const next = new URLSearchParams();
    if (fields.get('since')) next.set('since', String(fields.get('since')));
    if (fields.get('until')) next.set('until', String(fields.get('until')));
    setParams(next);
  }

  function paginate(value: number) {
    const next = new URLSearchParams(params);
    next.set('offset', String(value));
    setParams(next);
  }

  return <><PageHeading title="发布复盘" description="按内容版本查看人工回填的渠道数据和覆盖日期。" />
    <form className="editorial-card editorial-filter" key={`${since}-${until}`} onSubmit={filter}><label>数据开始日期<input type="date" name="since" defaultValue={since} /></label><label>数据结束日期<input type="date" name="until" defaultValue={until} /></label><button className="editorial-button primary">应用</button></form>
    <Feedback error={reports.error} retry={reports.refresh} />
    {!reports.error && !reports.data && <p role="status">正在加载复盘…</p>}
    {reports.data?.length === 0 && <p className="editorial-card editorial-empty">暂无已发布内容</p>}
    <div className="editorial-form">{reports.data?.map(report => <section className="editorial-card editorial-pad" key={report.version_id}>
      <div className="editorial-section-heading flush"><div><h2>{report.title}</h2><small>{report.product} · {report.channel} · 版本 {report.number} · 发布于 {dateTime(report.published_at)}</small></div><Link to={`/content-factory/${report.script_id}?version=${report.version_id}`}>打开版本<ArrowRight size={16} /></Link></div>
      <div className="editorial-columns">{([['曝光', report.impressions], ['点击', report.clicks], ['转化', report.conversions]] as const).map(([label, value]) => <div className="editorial-evidence-item" key={label}><small>{label}</small><p><strong>{value === null ? '—' : number.format(value)}</strong></p></div>)}</div>
      <small>{report.samples ? `${report.samples} 个填报日 · ${report.first_report} 至 ${report.last_report} · 更新 ${dateTime(report.updated_at)}` : '所选日期内暂无回填数据'}</small>
    </section>)}</div>
    {(offset > 0 || reports.data?.length === 30) && <div className="editorial-pagination"><button className="editorial-button" disabled={offset === 0} onClick={() => paginate(Math.max(0, offset - 30))}>上一页</button><button className="editorial-button" disabled={reports.data?.length !== 30} onClick={() => paginate(offset + 30)}>下一页</button></div>}
  </>;
}

export function PublicationMetrics({ versionId, canEdit }: { versionId: number; canEdit: boolean }) {
  const base = `/editorial/versions/${versionId}/metrics`;
  const [offset, setOffset] = useState(0);
  const records = useEditorial<Metric[]>(`${base}?offset=${offset}`);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<{ error?: string; message?: string }>({});

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    setBusy(true);
    try {
      await request(base, { method: 'PUT', body: {
        report_date: data.get('report_date'), impressions: Number(data.get('impressions')),
        clicks: Number(data.get('clicks')), conversions: Number(data.get('conversions')), source: data.get('source'),
      } });
      form.reset();
      setOffset(0);
      records.refresh();
      setNotice({ message: '渠道数据已保存' });
    } catch (reason) {
      setNotice({ error: (reason as Error).message });
    } finally {
      setBusy(false);
    }
  }

  return <section className="editorial-card editorial-pad editorial-form"><h2>渠道数据</h2><Feedback error={records.error} retry={records.refresh} /><Feedback {...notice} />
    {records.data?.length === 0 && <p>暂无渠道数据</p>}
    {!records.data && !records.error && <p role="status">正在加载渠道数据…</p>}
    <ul className="editorial-rule-list">{records.data?.map(row => <li key={row.report_date}><strong>{row.report_date}</strong><p>曝光 {number.format(row.impressions)} · 点击 {number.format(row.clicks)} · 转化 {number.format(row.conversions)}</p><small>{row.source} · {row.recorded_by}</small></li>)}</ul>
    {(offset > 0 || records.data?.length === 30) && <div className="editorial-pagination"><button className="editorial-button" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - 30))}>上一页</button><button className="editorial-button" disabled={records.data?.length !== 30} onClick={() => setOffset(offset + 30)}>下一页</button></div>}
    {canEdit && <form className="editorial-form" onSubmit={save}><p>同一日期再次填报会更新该日的数据。</p><div className="editorial-columns"><label>报表日期<input name="report_date" type="date" required /></label><label>数据来源<input name="source" required maxLength={180} placeholder="例如：渠道后台日报" /></label></div><div className="editorial-columns">{([['impressions', '曝光'], ['clicks', '点击'], ['conversions', '转化']] as const).map(([name, label]) => <label key={name}>{label}<input name={name} type="number" step={1} min={0} max={1000000000000} required /></label>)}</div><div><button className="editorial-button primary" disabled={busy}>保存渠道数据</button></div></form>}
  </section>;
}
