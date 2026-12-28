import { useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react';
import { Link, useBlocker, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { ArrowLeft, Download, Sparkles } from 'lucide-react';
import { dateTime, request, useEditorial, type ItemDetail, type Member, type Overview, type Reference, type Version } from '../services/editorial';
import { Feedback, PageHeading, StatusBadge } from './Workspace';
import { PublicationMetrics } from './Performance';

type Action = (path: string, body?: object) => Promise<void>;

export function NewContent() {
  const navigate = useNavigate();
  const overview = useEditorial<Overview>('/editorial/overview');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  async function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    const body = { ...Object.fromEntries(fields), source_url: fields.get('source_url') || null };
    setBusy(true);
    setError('');
    try {
      const created = await request<{ id: number }>('/editorial/content', { method: 'POST', body });
      navigate(`/content-factory/${created.id}`);
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return <><Link className="editorial-breadcrumb" to="/content-factory"><ArrowLeft size={16} />内容与发布</Link><PageHeading title="新建内容" description={overview.data?.channel ?? undefined} />
    <Feedback error={overview.error} retry={overview.refresh} />
    {overview.data && !overview.data.channel && <p className="editorial-notice">请联系管理员配置试点渠道。</p>}
    <form className="editorial-card editorial-form editorial-pad" onSubmit={create}>
      <Feedback error={error} />
      <div className="editorial-columns"><label>选题<input name="topic" required maxLength={180} /></label><label>产品<input name="product" required maxLength={180} /></label><label>受众<input name="audience" required maxLength={180} /></label></div>
      <label>标题<input name="title" required maxLength={180} /></label>
      <label>正文<textarea name="body" rows={9} maxLength={20000} /></label>
      <ReferenceInput />
      <div className="editorial-actions"><button className="editorial-button primary" disabled={busy || !overview.data?.channel}>{busy ? '正在创建…' : '创建草稿'}</button></div>
    </form></>;
}

export function ContentEditor({ member }: { member: Member }) {
  const { scriptId } = useParams();
  const [params, setParams] = useSearchParams();
  const content = useEditorial<ItemDetail>(`/editorial/content/${scriptId}`);
  const item = content.data;
  if (!item) return <><Feedback error={content.error} retry={content.refresh} />{!content.error && <p role="status">正在加载内容…</p>}</>;
  const selected = params.get('version');
  const version = selected ? item.versions.find(entry => entry.id === Number(selected)) : item.versions[0];
  return <><Link className="editorial-breadcrumb" to="/content-factory"><ArrowLeft size={16} />内容与发布</Link>
    <PageHeading title={item.title} description={`${item.product} · ${item.audience} · ${item.channel} · ${item.owner}`} action={<StatusBadge status={item.status} />} />
    <div className="editorial-filter editorial-card"><label>内容版本<select value={String(version?.id ?? '')} onChange={event => setParams(event.target.value === String(item.version_id) ? {} : { version: event.target.value })}>{!version && <option value="">版本不存在</option>}{item.versions.map(entry => <option key={entry.id} value={entry.id}>版本 {entry.number} · {dateTime(entry.created_at)}</option>)}</select></label></div>
    {version ? <VersionWorkspace key={version.id} member={member} item={item} version={version} refresh={content.refresh} showCurrent={() => setParams({})} /> : <Feedback error="没有找到所选版本" />}
  </>;
}

function VersionWorkspace({ member, item, version, refresh, showCurrent }: { member: Member; item: ItemDetail; version: Version; refresh: () => void; showCurrent: () => void }) {
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');
  const [busy, setBusy] = useState(false);
  const [preview, setPreview] = useState(false);
  const [title, setTitle] = useState(version.title);
  const [body, setBody] = useState(version.body);
  const [source, setSource] = useState(version.source_url);
  const [taskLink, setTaskLink] = useState<number>();
  const savedOnServer = useRef(false);
  const model = useEditorial<Overview>('/editorial/overview');
  const latest = item.version_id === version.id;
  const editable = latest && member.role === 'operator' && member.id === item.owner_id && ['draft', 'rejected', 'approved', 'published'].includes(version.status);
  const dirty = editable && (title !== version.title || body !== version.body || source !== version.source_url);
  const previous = item.versions.find(entry => entry.number === version.number - 1);
  const blocker = useBlocker(({ currentLocation, nextLocation }) => dirty && !savedOnServer.current && (
    currentLocation.pathname !== nextLocation.pathname || currentLocation.search !== nextLocation.search
  ));

  useEffect(() => {
    if (blocker.state !== 'blocked') return;
    if (window.confirm('当前版本有未保存的修改。确定离开？')) blocker.proceed();
    else blocker.reset();
  }, [blocker]);

  useEffect(() => {
    if (!dirty) return;
    const confirmLeave = (event: BeforeUnloadEvent) => { if (!savedOnServer.current) event.preventDefault(); };
    window.addEventListener('beforeunload', confirmLeave);
    return () => window.removeEventListener('beforeunload', confirmLeave);
  }, [dirty]);

  async function act(path: string, payload?: object) {
    setBusy(true);
    setError('');
    setMessage('');
    try {
      await request(path, { method: 'POST', body: payload });
      setMessage('已保存');
      if (path.endsWith('/versions')) {
        savedOnServer.current = true;
        showCurrent();
      }
      refresh();
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function generate() {
    setBusy(true);
    setError('');
    try {
      const task = await request<{ id: number }>(`/editorial/content/${item.id}/generate`, { method: 'POST' });
      setTaskLink(task.id);
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      setBusy(false);
    }
  }

  const endpoint = `/editorial/versions/${version.id}`;
  return <>
    <Feedback error={error} message={message} />
    {taskLink && <p className="editorial-notice" role="status">生成任务已提交。<Link to={`/tasks?task=${taskLink}`}>查看任务状态</Link></p>}
    <div className="editorial-editor-grid">
      <section className="editorial-card editorial-pad">
        <div className="editorial-section-heading flush"><div><h2>版本 {version.number}</h2><small>{version.generated_by ? `AI 初稿 · ${version.generated_by}` : '人工编辑'} · {dirty ? '有未保存修改' : '已保存'}</small></div><StatusBadge status={version.status} /></div>
        {editable && <div className="editorial-tabs"><button type="button" aria-pressed={!preview} onClick={() => setPreview(false)}>编辑</button><button type="button" aria-pressed={preview} onClick={() => setPreview(true)}>渠道预览</button></div>}
        {editable && !preview ? <form className="editorial-form" onSubmit={event => { event.preventDefault(); void act(`/editorial/content/${item.id}/versions`, { base_version_id: version.id, title, body, source_url: source || null }); }}>
          <label>标题<input required value={title} maxLength={180} onChange={event => setTitle(event.target.value)} /></label>
          <label>正文<textarea value={body} maxLength={20000} onChange={event => setBody(event.target.value)} rows={13} /></label>
          <ReferenceInput value={source} onChange={setSource} />
          <div className="editorial-actions"><button className="editorial-button primary" disabled={!dirty || busy}>保存为新版本</button>{version.status === 'draft' && <button type="button" className="editorial-button" onClick={generate} disabled={dirty || busy || !model.data?.model_configured}><Sparkles size={16} />生成 AI 草稿</button>}</div>
          {version.status === 'draft' && model.data && !model.data.model_configured && <small>模型未配置，可继续人工编辑。</small>}
        </form> : <article className="editorial-preview"><h3>{title}</h3><p>{body || '正文尚未填写'}</p>{!dirty && source && <a href={source} target="_blank" rel="noreferrer">查看参考资料</a>}</article>}
        {previous && <details className="editorial-diff"><summary>与上一个版本比较</summary><div className="editorial-two-columns"><div><strong>版本 {previous.number}</strong><p>{previous.title}{'\n\n'}{previous.body}</p></div><div><strong>版本 {version.number}</strong><p>{version.title}{'\n\n'}{version.body}</p></div></div></details>}
      </section>
      <section className="editorial-card editorial-pad editorial-form editorial-evidence">
        <h2>审校与发布</h2>
        <div className="editorial-evidence-item"><h3>规则预审</h3><p>{version.check_result ? (version.check_result.passed ? '规则检查通过，等待人工判断' : '命中拦截规则') : '尚未执行'}</p>
          {version.rule_version && <small>规则版本 {version.rule_version}</small>}
          {version.check_result?.violations.map((violation, index) => <p key={`${violation.rule_id}-${index}`}><mark>{violation.matched || violation.rule_id}</mark> {violation.description}{violation.regulation && ` · ${violation.regulation}`}</p>)}
        </div>
        {editable && version.status === 'draft' && <div className="editorial-actions"><button className="editorial-button" disabled={dirty || !body.trim() || busy} onClick={() => void act(`${endpoint}/check`)}>运行预审</button><button className="editorial-button primary" disabled={dirty || !version.check_result || busy} onClick={() => void act(`${endpoint}/submit`)}>送审</button></div>}
        {version.decided_at && <div className="editorial-evidence-item"><h3>审核结果</h3><p>{version.reviewer} · {dateTime(version.decided_at)}</p>{version.review_note && <p>{version.review_note}</p>}</div>}
        {version.reference_title && <div className="editorial-evidence-item"><h3>登记资料</h3><a href={version.source_url} target="_blank" rel="noreferrer">{version.reference_title}</a><p>{version.reference_scope} · {version.reference_effective_on} 生效{version.reference_active === 0 && ' · 已下架'}</p></div>}
        {member.role === 'reviewer' && version.status === 'in_review' && <ReviewActions endpoint={endpoint} busy={busy} canApprove={version.check_result?.passed === true} act={act} />}
        {version.scheduled_at && <div className="editorial-evidence-item"><h3>渠道排期</h3><p>{dateTime(version.scheduled_at)}</p>{version.publication_status === 'failed' && <p>发布失败</p>}{version.publication_status === 'unconfirmed' && <p>待核对渠道结果</p>}{version.publication_note && <p>{version.publication_note}</p>}{version.receipt_url && <a href={version.receipt_url} target="_blank" rel="noreferrer">渠道回执 · {dateTime(version.published_at)}</a>}</div>}
        {member.role === 'publisher' && <PublicationActions version={version} latest={latest} endpoint={endpoint} busy={busy} act={act} />}
      </section>
    </div>
    {version.status === 'published' && <PublicationMetrics versionId={version.id} canEdit={member.role === 'publisher'} />}
  </>;
}

function ReferenceInput({ value, onChange }: { value?: string; onChange?: (value: string) => void }) {
  const references = useEditorial<Reference[]>('/editorial/references');
  return <><label>参考资料链接<input name="source_url" type="url" list="registered-references" placeholder="https://" value={value} onChange={onChange ? event => onChange(event.target.value) : undefined} /></label>
    <datalist id="registered-references">{references.data?.filter(item => item.active).map(item => <option key={item.id} value={item.url}>{item.title}</option>)}</datalist></>;
}

function ReviewActions({ endpoint, busy, canApprove, act }: { endpoint: string; busy: boolean; canApprove: boolean; act: Action }) {
  const [note, setNote] = useState('');
  return <div className="editorial-form">
    <label>审核意见<textarea value={note} onChange={event => setNote(event.target.value)} maxLength={2000} rows={3} /></label>
    <div className="editorial-actions"><button className="editorial-button" disabled={busy || !note.trim()} onClick={() => void act(`${endpoint}/decision`, { decision: 'rejected', note })}>退回此版本</button><button className="editorial-button primary" disabled={busy || !canApprove} onClick={() => void act(`${endpoint}/decision`, { decision: 'approved', note })}>通过此版本</button></div>
  </div>;
}

function PublicationActions({ version, latest, endpoint, busy, act }: { version: Version; latest: boolean; endpoint: string; busy: boolean; act: Action }) {
  const [result, setResult] = useState('published');

  function submitForm(event: FormEvent<HTMLFormElement>, suffix: string, toBody: (form: FormData) => object) {
    event.preventDefault();
    void act(`${endpoint}/${suffix}`, toBody(new FormData(event.currentTarget)));
  }

  let action: ReactNode = null;
  if (latest && version.status === 'approved') action = <form className="editorial-form" onSubmit={event => submitForm(event, 'schedule', form => ({ scheduled_at: new Date(String(form.get('date'))).toISOString() }))}><label>计划发布时间<input type="datetime-local" name="date" required /></label><button className="editorial-button primary" disabled={busy}>确认排期</button></form>;
  if (version.status === 'scheduled') action = <form className="editorial-form" onSubmit={event => submitForm(event, 'receipt', form => ({ status: result, receipt_url: form.get('url') || null, published_at: form.get('date') ? new Date(String(form.get('date'))).toISOString() : null, note: form.get('note') }))}>
    <label>发布结果<select value={result} onChange={event => setResult(event.target.value)}><option value="published">已发布</option><option value="unconfirmed">待核对</option><option value="failed">失败</option></select></label>
    {result === 'published' && <><label>渠道链接<input type="url" name="url" required /></label><label>实际发布时间<input type="datetime-local" name="date" required /></label></>}
    <label>发布备注<textarea name="note" required={result !== 'published'} rows={2} maxLength={2000} /></label><button className="editorial-button primary" disabled={busy}>记录发布结果</button>
  </form>;
  return <>{['scheduled', 'published'].includes(version.status) && <a className="editorial-button" href={`/api${endpoint}/export`} download><Download size={16} />导出已审版本</a>}{action}</>;
}
