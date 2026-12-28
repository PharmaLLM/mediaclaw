import { useCallback, useEffect, useState } from 'react';

export type Role = 'operator' | 'reviewer' | 'publisher' | 'admin';
export type Status = 'draft' | 'in_review' | 'rejected' | 'approved' | 'scheduled' | 'published';
export type Member = { id: number; username: string; name: string; role: Role };
export type Overview = { counts: Partial<Record<Status, number>>; channel: string | null; model_configured: boolean; updated_at: string };
export type Item = {
  id: number; owner_id: number; owner: string; topic: string; product: string; audience: string; channel: string;
  version_id: number; number: number; title: string; status: Status; created_at: string;
  scheduled_at: string | null; published_at: string | null; review_note: string | null;
};
export type Version = {
  id: number; number: number; title: string; body: string; source_url: string; status: Status; created_at: string;
  generated_by: string; rule_version: string | null;
  check_result: null | { passed: boolean; violations: { rule_id: string; matched: string; description: string; regulation?: string }[] };
  reviewer: string | null; decided_at: string | null; review_note: string | null;
  publication_status: 'scheduled' | 'failed' | 'unconfirmed' | 'published' | null;
  scheduled_at: string | null; published_at: string | null; receipt_url: string | null; publication_note: string | null;
  reference_title: string | null; reference_scope: string | null; reference_effective_on: string | null; reference_active: number | null;
};
export type ItemDetail = Item & { versions: Version[] };
export type Review = { version_id: number; script_id: number; number: number; title: string; submitter: string; reviewer: string | null; submitted_at: string; decision: 'approved' | 'rejected' | null; note: string };
export type Task = { id: number; script_id: number; status: 'queued' | 'running' | 'completed' | 'failed'; error: string; attempts: number; updated_at: string; result_version_id: number | null };
export type Account = Member & { active: boolean };
export type RuleSet = { id: number; blocked_terms: string[]; created_at: string };
export type Audit = { id: number; action: string; resource_id: number; actor: string; created_at: string };
export type Reference = { id: number; title: string; url: string; scope: string; effective_on: string; active: number };

export const roleLabels: Record<Role, string> = { operator: '内容运营', reviewer: '合规审核', publisher: '渠道发布', admin: '平台管理员' };
export const statusLabels: Record<Status, string> = { draft: '草稿', in_review: '待审核', rejected: '已退回', approved: '已通过', scheduled: '待发布', published: '已发布' };
export const taskLabels: Record<Task['status'], string> = { queued: '排队中', running: '正在生成', completed: '已完成', failed: '失败' };

export class RequestError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

export async function request<T>(path: string, options?: { method?: string; body?: object; signal?: AbortSignal }): Promise<T> {
  const response = await fetch(`/api${path}`, {
    method: options?.method,
    body: options?.body ? JSON.stringify(options.body) : undefined,
    headers: options?.body ? { 'Content-Type': 'application/json' } : undefined,
    signal: options?.signal,
  });
  if (!response.ok) {
    const data: { detail?: string | { msg: string }[] } = await response.json().catch(() => ({}));
    if (response.status === 401 && !path.startsWith('/session/')) window.dispatchEvent(new Event('editorial-session-ended'));
    throw new RequestError(response.status, typeof data.detail === 'string' ? data.detail : data.detail?.[0]?.msg ?? `请求失败（${response.status}）`);
  }
  return response.status === 204 ? undefined as T : response.json() as Promise<T>;
}

export function useEditorial<T>(path: string) {
  const [revision, setRevision] = useState(0);
  const [state, setState] = useState<{ path: string; data?: T; error?: string }>({ path: '' });
  const refresh = useCallback(() => setRevision(value => value + 1), []);

  useEffect(() => {
    const controller = new AbortController();
    request<T>(path, { signal: controller.signal }).then(
      data => setState({ path, data }),
      (error: Error) => { if (!controller.signal.aborted) setState({ path, error: error.message }); },
    );
    return () => controller.abort();
  }, [path, revision]);

  return { ...(state.path === path ? state : {}), refresh };
}

export function dateTime(value: string | null) {
  if (!value) return '—';
  const source = value.includes('T') ? value : `${value.replace(' ', 'T')}Z`;
  return new Intl.DateTimeFormat('zh-CN', { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(source));
}
