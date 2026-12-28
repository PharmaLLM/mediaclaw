import { useEffect, useState, type FormEvent, type ReactNode } from 'react';
import { Link, NavLink, useSearchParams } from 'react-router-dom';
import { Activity, ArrowRight, BarChart3, BookOpen, Bot, Brain, CalendarDays, CheckCircle2, ClipboardList, FileText, GitMerge, LayoutDashboard, LogOut, Menu, MessageCircle, Monitor, Package, Plus, Settings, Shield, Sparkles, Stethoscope, TrendingUp, Users, Waves, Workflow, type LucideIcon } from 'lucide-react';
import { dateTime, request, RequestError, roleLabels, statusLabels, useEditorial, type Item, type Member, type Overview, type Review, type Status } from '../services/editorial';
import './workspace.css';

const navigationGroups: { title: string; links: [label: string, path: string, icon: LucideIcon, adminOnly?: boolean][] }[] = [
  { title: '总览', links: [
    ['全局业务总览', '/dashboard', LayoutDashboard, true], ['AI 助手', '/ai-agent', Bot, true],
  ] },
  { title: '业务运营', links: [
    ['患者互动', '/patient', MessageCircle, true], ['医生触达', '/doctor', Stethoscope, true],
    ['药房运营', '/supply-chain', Package, true], ['竞品分析', '/product-analysis', TrendingUp, true],
    ['竞品监控', '/competitor-monitor', Monitor, true],
  ] },
  { title: '内容与合规', links: [
    ['内容工作台', '/content-workbench', LayoutDashboard], ['内容与发布', '/content-factory', FileText], ['审批记录', '/approval', ClipboardList],
    ['智能内容', '/ai-content', Sparkles, true], ['内容优化', '/ad-optimization', TrendingUp, true],
    ['合规检查', '/compliance', Shield, true], ['内容资产库', '/legacy-content', BookOpen, true],
  ] },
  { title: '数据分析', links: [
    ['发布复盘', '/performance', BarChart3], ['归因分析', '/attribution', GitMerge, true], ['报告', '/reports', BarChart3, true],
  ] },
  { title: '自动化', links: [
    ['任务中心', '/tasks', CalendarDays], ['工作流', '/execution', Workflow, true],
    ['多 Agent 协作', '/collaboration', Users, true], ['智能中枢', '/brain', Brain, true],
  ] },
  { title: '系统管理', links: [
    ['管理后台', '/admin', Settings, true], ['知识库', '/knowledge-base', BookOpen, true],
    ['系统操作审批', '/legacy-approval', ClipboardList, true], ['可观测', '/observability', Activity, true],
    ['系统设置', '/settings', Settings, true],
  ] },
];

export function SessionGate({ children }: { children: (member: Member) => ReactNode }) {
  const [member, setMember] = useState<Member | null>();
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    request<Member>('/session/me', { signal: controller.signal }).then(setMember, (reason: Error) => {
      if (controller.signal.aborted) return;
      setMember(null);
      if (!(reason instanceof RequestError) || reason.status !== 401) setError(reason.message);
    });
    const expired = () => setMember(null);
    window.addEventListener('editorial-session-ended', expired);
    return () => {
      controller.abort();
      window.removeEventListener('editorial-session-ended', expired);
    };
  }, []);

  async function login(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true);
    setError('');
    try {
      await request('/session/login', { method: 'POST', body: { username: form.get('username'), password: form.get('password') } });
      setMember(await request<Member>('/session/me'));
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function logout() {
    try {
      await request('/session/logout', { method: 'POST' });
      setMember(null);
      setError('');
    } catch (reason) {
      setError((reason as Error).message);
    }
  }

  if (member === undefined) return <div className="editorial-login"><p role="status">正在检查登录状态…</p></div>;
  if (!member) return (
    <main className="editorial-login">
      <div className="editorial-login-layout">
        <div className="editorial-login-brand"><Brand /><h1>医药新媒体运营平台</h1></div>
        <form className="editorial-card editorial-login-form" onSubmit={login}>
          <h2>登录工作台</h2>
          <Feedback error={error} />
          <label>账号<input name="username" autoComplete="username" required /></label>
          <label>密码<input name="password" type="password" autoComplete="current-password" required /></label>
          <button className="editorial-button primary" disabled={busy}>{busy ? '正在登录…' : '登录'}<ArrowRight size={16} /></button>
        </form>
      </div>
    </main>
  );

  return <WorkspaceShell member={member} error={error} logout={logout}>{children(member)}</WorkspaceShell>;
}

function Brand() {
  return <div className="editorial-brand"><span><Waves size={21} /></span><strong>MediaClaw</strong></div>;
}

function WorkspaceShell({ member, error, logout, children }: { member: Member; error: string; logout: () => void; children: ReactNode }) {
  const [menuOpen, setMenuOpen] = useState(false);
  const admin = member.role === 'admin';
  return (
    <div className="editorial-shell">
      <aside className="editorial-sidebar">
        <div className="editorial-sidebar-top"><Link to={admin ? '/dashboard' : '/content-workbench'} className="editorial-brand-link"><Brand /></Link><button type="button" className="editorial-button editorial-menu" aria-controls="workspace-nav" aria-expanded={menuOpen} onClick={() => setMenuOpen(!menuOpen)}><Menu size={18} />菜单</button></div>
        <nav id="workspace-nav" className={menuOpen ? 'editorial-sidebar-content open' : 'editorial-sidebar-content'} aria-label="主导航">
          {navigationGroups.map(({ title, links }) => {
            const visible = links.filter(([, , , adminOnly]) => admin || !adminOnly);
            if (!visible.length) return null;
            return <section key={title} className="editorial-nav-group" aria-label={title}>
              <h2>{title}</h2>
              <ul>{visible.map(([label, path, Icon]) => <li key={path}>
                <NavLink to={path} onClick={() => setMenuOpen(false)}><Icon size={17} aria-hidden="true" /><span>{label}</span></NavLink>
              </li>)}</ul>
            </section>;
          })}
        </nav>
      </aside>
      <div className="editorial-body">
        <header className="editorial-top"><span>医药新媒体运营平台</span><div><span className="editorial-account">{member.name} · {roleLabels[member.role]}</span><button type="button" className="editorial-button quiet" onClick={logout}><LogOut size={16} />退出</button></div></header>
        <main className="editorial-main"><Feedback error={error} />{children}</main>
      </div>
    </div>
  );
}

export function Feedback({ error, retry, message }: { error?: string; retry?: () => void; message?: string }) {
  if (error) return <div className="editorial-alert" role="alert"><span>{error}</span>{retry && <button className="editorial-button" onClick={retry}>重新加载</button>}</div>;
  if (message) return <p role="status" className="editorial-feedback"><CheckCircle2 size={16} />{message}</p>;
  return null;
}

export function PageHeading({ title, description, action }: { title: string; description?: string; action?: ReactNode }) {
  return <div className="editorial-heading"><div><h1>{title}</h1>{description && <p>{description}</p>}</div>{action}</div>;
}

export function StatusBadge({ status }: { status: Status }) {
  return <span className={`editorial-badge ${status}`}>{statusLabels[status]}</span>;
}

export function ContentRows({ items, selected, empty = '暂无符合条件的内容' }: { items: Item[]; selected?: boolean; empty?: string }) {
  if (!items.length) return <p className="editorial-empty">{empty}</p>;
  return <ul className="editorial-rows">{items.map(item => (
    <li key={item.id}><Link to={`/content-factory/${item.id}`}><FileText size={19} /><div><strong>{item.title}</strong><small>{item.product} · {item.channel} · 版本 {item.number}{selected && item.review_note ? ` · ${item.review_note}` : ''}</small>{item.scheduled_at && <small>排期 {dateTime(item.scheduled_at)}</small>}</div><StatusBadge status={item.status} /><ArrowRight size={16} /></Link></li>
  ))}</ul>;
}

export function Workbench({ member }: { member: Member }) {
  const overview = useEditorial<Overview>('/editorial/overview');
  const status = member.role === 'reviewer' ? 'in_review' : member.role === 'publisher' ? 'approved' : undefined;
  const items = useEditorial<Item[]>(`/editorial/content?limit=15${status ? `&status=${status}` : ''}${member.role === 'operator' ? '&mine=true' : ''}`);
  const statuses: Status[] = [member.role === 'publisher' ? 'approved' : 'draft', 'in_review', 'scheduled', 'published'];
  return (
    <>
      <PageHeading title="运营工作台" description={overview.data?.channel ? `${overview.data.channel} · 内容试点` : '内容试点'} action={member.role === 'operator' && <Link className="editorial-button primary" to="/content-factory/new"><Plus size={17} />新建内容</Link>} />
      <Feedback error={overview.error} retry={overview.refresh} />
      {overview.data && !overview.data.channel && <p className="editorial-notice">试点渠道尚未配置。{member.role === 'admin' ? <Link to="/admin">前往管理后台</Link> : '请联系平台管理员配置。'}</p>}
      <div className="editorial-stats">{statuses.map(key => <Link className="editorial-card editorial-stat" key={key} to={`/content-factory?status=${key}`}><span>{statusLabels[key]}</span><strong>{overview.data ? overview.data.counts[key] ?? 0 : '—'}</strong></Link>)}</div>
      <section className="editorial-card"><div className="editorial-section-heading"><div><h2>{member.role === 'reviewer' ? '待审核内容' : member.role === 'publisher' ? '待排期内容' : member.role === 'operator' ? '我的内容' : '最新内容'}</h2>{overview.data && <small>数据更新于 {dateTime(overview.data.updated_at)}</small>}</div><Link to="/content-factory">查看内容库 <ArrowRight size={16} /></Link></div>
        <Feedback error={items.error} retry={items.refresh} />{items.data ? <ContentRows items={items.data} selected /> : !items.error && <p className="editorial-empty" role="status">正在加载内容…</p>}
      </section>
    </>
  );
}

export function ContentLibrary({ member }: { member: Member }) {
  const [params, setParams] = useSearchParams();
  const status = params.get('status') ?? '';
  const offset = Number(params.get('offset')) || 0;
  const items = useEditorial<Item[]>(`/editorial/content?limit=30&offset=${offset}${status ? `&status=${encodeURIComponent(status)}` : ''}`);
  const paginate = (value: number) => setParams({ ...(status ? { status } : {}), ...(value ? { offset: String(value) } : {}) });
  return <><PageHeading title="内容与发布" action={member.role === 'operator' && <Link className="editorial-button primary" to="/content-factory/new"><Plus size={17} />新建内容</Link>} /><section className="editorial-card">
    <div className="editorial-filter"><label>内容状态<select value={status} onChange={event => setParams(event.target.value ? { status: event.target.value } : {})}><option value="">全部</option>{Object.entries(statusLabels).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select></label></div>
    <Feedback error={items.error} retry={items.refresh} />{items.data ? <ContentRows items={items.data} /> : !items.error && <p className="editorial-empty" role="status">正在加载内容…</p>}
    {(offset > 0 || items.data?.length === 30) && <div className="editorial-pagination"><button className="editorial-button" disabled={offset === 0} onClick={() => paginate(Math.max(0, offset - 30))}>上一页</button><button className="editorial-button" disabled={items.data?.length !== 30} onClick={() => paginate(offset + 30)}>下一页</button></div>}
  </section></>;
}

export function ReviewQueue({ member }: { member: Member }) {
  const [params, setParams] = useSearchParams();
  const status = params.get('status') ?? (member.role === 'reviewer' ? 'pending' : 'all');
  const date = params.get('date') ?? '';
  const mine = params.get('reviewed') === 'mine';
  const offset = Math.max(0, Number(params.get('offset')) || 0);
  const reviews = useEditorial<Review[]>(`/editorial/reviews?limit=30&offset=${offset}${status === 'all' ? '' : `&status=${encodeURIComponent(status)}`}${date ? `&submitted_on=${encodeURIComponent(date)}` : ''}${mine ? `&reviewer_id=${member.id}` : ''}`);
  function updateFilter(name: string, value: string) {
    const next = new URLSearchParams(params);
    next.delete('offset');
    if (value) next.set(name, value);
    else next.delete(name);
    setParams(next);
  }
  function page(value: number) {
    const next = new URLSearchParams(params);
    next.set('offset', String(value));
    setParams(next);
  }
  return <><PageHeading title={member.role === 'operator' ? '我提交的审批' : '审批记录'} /><section className="editorial-card">
    <div className="editorial-filter"><label>审批状态<select value={status} onChange={event => updateFilter('status', event.target.value)}><option value="pending">待审核</option><option value="all">全部</option><option value="approved">已通过</option><option value="rejected">已退回</option></select></label><label>提交日期（UTC）<input type="date" value={date} onChange={event => updateFilter('date', event.target.value)} /></label>{member.role === 'reviewer' && <label><input type="checkbox" checked={mine} onChange={event => { const next = new URLSearchParams(params); next.delete('offset'); if (event.target.checked) { next.set('status', 'all'); next.set('reviewed', 'mine'); } else next.delete('reviewed'); setParams(next); }} />我已处理</label>}</div>
    <Feedback error={reviews.error} retry={reviews.refresh} />
    {reviews.data?.length === 0 && <p className="editorial-empty">暂无审批记录</p>}
    {!reviews.data && !reviews.error && <p className="editorial-empty" role="status">正在加载审批记录…</p>}
    <ul className="editorial-rows">{reviews.data?.map(review => <li key={review.version_id}><Link to={`/content-factory/${review.script_id}?version=${review.version_id}`}><ClipboardList size={19} /><div><strong>{review.title}</strong><small>版本 {review.number} · {review.submitter} · {dateTime(review.submitted_at)}{review.reviewer && ` · 审核 ${review.reviewer}`}</small>{review.note && <small>{review.note}</small>}</div><StatusBadge status={review.decision ?? 'in_review'} /><ArrowRight size={16} /></Link></li>)}</ul>
    {(offset > 0 || reviews.data?.length === 30) && <div className="editorial-pagination"><button className="editorial-button" disabled={offset === 0} onClick={() => page(Math.max(0, offset - 30))}>上一页</button><button className="editorial-button" disabled={reviews.data?.length !== 30} onClick={() => page(offset + 30)}>下一页</button></div>}
  </section></>;
}
