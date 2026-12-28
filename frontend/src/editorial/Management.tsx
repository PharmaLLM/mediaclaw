import { useEffect, useState, type FormEvent } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { ArrowRight, RefreshCw, UserPlus } from 'lucide-react';
import { dateTime, request, roleLabels, taskLabels, useEditorial, type Account, type Audit, type Member, type Overview, type Reference, type Role, type RuleSet, type Task } from '../services/editorial';
import { Feedback, PageHeading } from './Workspace';

const actionLabels: Record<string, string> = {
  member_created: '创建成员', member_disabled: '停用成员', member_enabled: '启用成员', member_role_updated: '调整成员角色', channel_updated: '更新渠道',
  rules_published: '发布规则', review_submitted: '送审', review_approved: '通过审核', review_rejected: '退回审核',
  publication_scheduled: '排期', publication_exported: '导出已审版本', publication_published: '登记发布回执',
  publication_failed: '登记发布失败', publication_unconfirmed: '登记待核对',
  reference_registered: '登记参考资料', reference_enabled: '启用参考资料', reference_retired: '下架参考资料',
  metrics_recorded: '回填渠道数据',
};

export function AdminConsole({ member }: { member: Member }) {
  const [params, setParams] = useSearchParams();
  const tab = params.get('tab') ?? 'members';
  return <><PageHeading title="管理后台" description="配置试点成员、发布渠道和预审规则，查看操作记录。" />
    <div className="editorial-tabs" aria-label="管理分类">{[['members', '成员与权限'], ['channel', '试点渠道'], ['rules', '规则版本'], ['references', '参考资料'], ['audit', '操作审计']].map(([key, label]) => <button type="button" aria-pressed={tab === key} key={key} onClick={() => setParams({ tab: key })}>{label}</button>)}</div>
    {tab === 'members' && <Members member={member} />}{tab === 'channel' && <Channel />}{tab === 'rules' && <Rules />}{tab === 'references' && <References />}{tab === 'audit' && <AuditLog />}
  </>;
}

function Members({ member }: { member: Member }) {
  const accounts = useEditorial<Account[]>('/editorial/admin/members');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  async function add(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    setBusy(true);
    setError('');
    try {
      await request('/editorial/admin/members', { method: 'POST', body: Object.fromEntries(new FormData(form)) });
      form.reset();
      accounts.refresh();
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function update(account: Account, changes: { active: boolean; role?: Role }) {
    setBusy(true);
    setError('');
    try {
      await request(`/editorial/admin/members/${account.id}`, { method: 'PATCH', body: changes });
      accounts.refresh();
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return <div className="editorial-editor-grid">
    <section className="editorial-card editorial-pad"><h2>成员</h2><Feedback error={accounts.error} retry={accounts.refresh} />{!accounts.data && !accounts.error && <p role="status">正在加载成员…</p>}
      <ul className="editorial-rows inner">{accounts.data?.map(account => <li key={account.id}><div className="editorial-admin-row"><div><strong>{account.name}</strong><small>{account.username} · {roleLabels[account.role]} · {account.active ? '已启用' : '已停用'}</small></div>{account.id !== member.id && <div className="editorial-actions"><label className="editorial-inline-field"><span className="sr-only">{account.name}的角色</span><select disabled={busy} value={account.role} onChange={event => void update(account, { active: Boolean(account.active), role: event.target.value as Role })}>{Object.entries(roleLabels).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select></label><button className="editorial-button" disabled={busy} onClick={() => void update(account, { active: !account.active })}>{account.active ? '停用' : '启用'}</button></div>}</div></li>)}</ul>
    </section>
    <form className="editorial-card editorial-pad editorial-form" onSubmit={add}><h2>新增成员</h2><Feedback error={error} /><label>登录账号<input name="username" required pattern="[A-Za-z0-9_.@\-]+" maxLength={64} autoComplete="off" /></label><label>显示名称<input name="name" required maxLength={180} /></label><label>初始密码<input name="password" type="password" minLength={12} maxLength={256} required autoComplete="new-password" /></label><label>角色<select name="role">{Object.entries(roleLabels).map(([key, label]) => <option key={key} value={key as Role}>{label}</option>)}</select></label><button className="editorial-button primary" disabled={busy}><UserPlus size={16} />创建成员</button></form>
  </div>;
}

function Channel() {
  const overview = useEditorial<Overview>('/editorial/overview');
  const [notice, setNotice] = useState<{ error?: string; message?: string }>({});
  const [busy, setBusy] = useState(false);

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const name = new FormData(event.currentTarget).get('name');
    setBusy(true);
    try {
      await request('/editorial/admin/channel', { method: 'PUT', body: { name } });
      setNotice({ message: '试点渠道已保存' });
      overview.refresh();
    } catch (reason) {
      setNotice({ error: (reason as Error).message });
    } finally {
      setBusy(false);
    }
  }

  return <section className="editorial-card editorial-pad"><h2>试点发布渠道</h2><Feedback error={overview.error} retry={overview.refresh} /><Feedback {...notice} />
    {overview.data ? <form key={overview.data.channel ?? ''} className="editorial-form" onSubmit={save}><p>试点使用人工导出与回执登记。修改名称只应用于之后创建的内容。</p><label>渠道名称<input name="name" defaultValue={overview.data.channel ?? ''} required maxLength={180} /></label><div><button className="editorial-button primary" disabled={busy}>保存渠道</button></div></form> : !overview.error && <p role="status">正在加载渠道…</p>}
  </section>;
}

function Rules() {
  const rules = useEditorial<RuleSet[]>('/editorial/admin/rules');
  const [notice, setNotice] = useState<{ error?: string; message?: string }>({});
  const [busy, setBusy] = useState(false);
  const [preview, setPreview] = useState<{ passed: boolean; violations: { matched: string; description: string }[] }>();

  async function testRules(form: HTMLFormElement | null) {
    if (!form) return;
    const data = new FormData(form);
    const sample = String(data.get('sample')).trim();
    if (!sample) {
      setNotice({ error: '请填写试跑文本' });
      return;
    }
    const blockedTerms = String(data.get('terms')).split('\n').map(term => term.trim()).filter(Boolean);
    setBusy(true);
    setNotice({});
    try {
      setPreview(await request('/editorial/admin/rules/preview', { method: 'POST', body: { blocked_terms: blockedTerms, sample } }));
    } catch (reason) {
      setNotice({ error: (reason as Error).message });
    } finally {
      setBusy(false);
    }
  }

  async function publish(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const blockedTerms = String(new FormData(event.currentTarget).get('terms')).split('\n').map(term => term.trim()).filter(Boolean);
    setBusy(true);
    try {
      await request('/editorial/admin/rules', { method: 'POST', body: { blocked_terms: blockedTerms } });
      setNotice({ message: '新版本已生效' });
      setPreview(undefined);
      rules.refresh();
    } catch (reason) {
      setNotice({ error: (reason as Error).message });
    } finally {
      setBusy(false);
    }
  }

  return <div className="editorial-editor-grid"><section className="editorial-card editorial-pad"><h2>规则版本历史</h2><Feedback error={rules.error} retry={rules.refresh} />
    {!rules.data && !rules.error && <p role="status">正在加载规则…</p>}{rules.data?.length === 0 && <p>目前使用内置规则。</p>}
    <ul className="editorial-rule-list">{rules.data?.map((item, index) => <li key={item.id}><strong>版本 {item.id}{index === 0 ? ' · 当前生效' : ''}</strong><small>{dateTime(item.created_at)}</small><p>{item.blocked_terms.join('、') || '无自定义禁用词'}</p></li>)}</ul></section>
    <form key={rules.data?.[0]?.id ?? 0} className="editorial-card editorial-pad editorial-form" onSubmit={publish}><h2>自定义规则草稿</h2><Feedback {...notice} /><label>每行一个禁用词<textarea name="terms" rows={6} defaultValue={rules.data?.[0]?.blocked_terms.join('\n') ?? ''} /></label><label>试跑文本<textarea name="sample" rows={3} maxLength={20000} /></label>
      {preview && <div className="editorial-evidence-item" role="status"><strong>{preview.passed ? '试跑通过' : '试跑命中拦截规则'}</strong>{preview.violations.map((item, index) => <p key={index}>{item.matched} · {item.description}</p>)}</div>}
      <div className="editorial-actions"><button type="button" className="editorial-button" disabled={busy || !rules.data} onClick={event => void testRules(event.currentTarget.form)}>试跑</button><button className="editorial-button primary" disabled={busy || !rules.data}>发布并生效</button></div></form>
  </div>;
}

function AuditLog() {
  const [offset, setOffset] = useState(0);
  const log = useEditorial<Audit[]>(`/editorial/admin/audit?offset=${offset}`);
  return <section className="editorial-card editorial-pad"><h2>操作审计</h2><Feedback error={log.error} retry={log.refresh} />
    {log.data?.length === 0 && <p className="editorial-empty">暂无操作记录</p>}
    {!log.data && !log.error && <p role="status">正在加载审计记录…</p>}
    <ul className="editorial-rows inner">{log.data?.map(item => <li key={item.id}><div className="editorial-admin-row"><div><strong>{actionLabels[item.action] ?? item.action}</strong><small>{item.actor} · 记录 #{item.resource_id} · {dateTime(item.created_at)}</small></div></div></li>)}</ul>
    {(offset > 0 || log.data?.length === 50) && <div className="editorial-pagination"><button className="editorial-button" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - 50))}>上一页</button><button className="editorial-button" disabled={log.data?.length !== 50} onClick={() => setOffset(offset + 50)}>下一页</button></div>}
  </section>;
}

function References() {
  const [offset, setOffset] = useState(0);
  const records = useEditorial<Reference[]>(`/editorial/references?offset=${offset}`);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  async function save(method: 'POST' | 'PATCH', body: object, id?: number) {
    setBusy(true);
    setError('');
    try {
      await request(`/editorial/admin/references${id === undefined ? '' : `/${id}`}`, { method, body });
      if (id === undefined) setOffset(0);
      records.refresh();
      return true;
    } catch (reason) {
      setError((reason as Error).message);
      return false;
    } finally {
      setBusy(false);
    }
  }

  return <div className="editorial-editor-grid"><section className="editorial-card editorial-pad"><h2>已登记资料</h2><Feedback error={records.error} retry={records.refresh} />
    {!records.data && !records.error && <p role="status">正在加载资料…</p>}{records.data?.length === 0 && <p className="editorial-empty">暂无登记资料</p>}
    <ul className="editorial-rows inner">{records.data?.map(item => <li key={item.id}><div className="editorial-admin-row"><div><a href={item.url} target="_blank" rel="noreferrer" className="text-blue-700 underline">{item.title}</a><small>{item.scope} · {item.effective_on} 生效 · {item.active ? '已启用' : '已下架'}</small></div><button className="editorial-button" disabled={busy} onClick={() => void save('PATCH', { active: !item.active }, item.id)}>{item.active ? '下架' : '启用'}</button></div></li>)}</ul>
    {(offset > 0 || records.data?.length === 50) && <div className="editorial-pagination"><button className="editorial-button" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - 50))}>上一页</button><button className="editorial-button" disabled={records.data?.length !== 50} onClick={() => setOffset(offset + 50)}>下一页</button></div>}
  </section><form className="editorial-card editorial-pad editorial-form" onSubmit={async event => { event.preventDefault(); const form = event.currentTarget; if (await save('POST', Object.fromEntries(new FormData(form)))) form.reset(); }}>
    <h2>登记资料</h2><Feedback error={error} /><label>资料名称<input name="title" maxLength={180} required /></label><label>来源链接<input name="url" type="url" required /></label><label>适用范围<input name="scope" maxLength={180} required /></label><label>生效日期<input name="effective_on" type="date" required /></label><button className="editorial-button primary" disabled={busy}>保存资料</button>
  </form></div>;
}

export function TaskCenter() {
  const [params] = useSearchParams();
  const id = params.get('task');
  const tasks = useEditorial<Task[]>('/editorial/tasks');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const { refresh } = tasks;

  useEffect(() => {
    const timer = window.setInterval(refresh, 4000);
    return () => window.clearInterval(timer);
  }, [refresh]);

  async function retry(taskId: number) {
    setBusy(true);
    setError('');
    try {
      await request(`/editorial/tasks/${taskId}/retry`, { method: 'POST' });
      refresh();
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return <><PageHeading title="任务中心" action={<button className="editorial-button" onClick={refresh}><RefreshCw size={16} />刷新</button>} />
    <section className="editorial-card editorial-pad"><h2>最近的 AI 草稿任务</h2><Feedback error={error || tasks.error} retry={tasks.error ? refresh : undefined} />
      {tasks.data?.length === 0 && <p className="editorial-empty">暂无生成任务</p>}{!tasks.data && !tasks.error && <p role="status">正在加载任务…</p>}
      <ul className="editorial-rows inner">{tasks.data?.map(task => <li key={task.id} className={String(task.id) === id ? 'editorial-highlight' : ''}><div className="editorial-admin-row"><div><strong>草稿生成 #{task.id} · {taskLabels[task.status]}</strong><small>尝试 {task.attempts} 次 · {dateTime(task.updated_at)}</small>{task.error && <small>{task.error}</small>}</div><div className="editorial-actions">{task.status === 'failed' && <button type="button" className="editorial-button" disabled={busy} onClick={() => void retry(task.id)}>重试</button>}<Link className="editorial-button" to={`/content-factory/${task.script_id}${task.result_version_id ? `?version=${task.result_version_id}` : ''}`}>查看内容<ArrowRight size={16} /></Link></div></div></li>)}</ul>
    </section></>;
}
