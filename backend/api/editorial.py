import json
from datetime import date
from sqlite3 import IntegrityError
from typing import Annotated, Literal

from fastapi import APIRouter, Cookie, Depends, HTTPException, Query, Request, Response
from fastapi.responses import PlainTextResponse
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, HttpUrl, StringConstraints

from models.database import database
from services import editorial, editorial_tasks
from services.editorial_identity import (
    CurrentMember, Member, Role, SESSION_COOKIE, SESSION_SECONDS, audit,
    create_member, require_admin, require_role, sign_in, sign_out,
)


editorial_router = APIRouter(prefix="/api/editorial", tags=["editorial"])
identity_router = APIRouter(prefix="/api/session", tags=["session"])
Operator = Annotated[Member, Depends(require_role("operator"))]
Reviewer = Annotated[Member, Depends(require_role("reviewer"))]
Publisher = Annotated[Member, Depends(require_role("publisher"))]
Admin = Annotated[Member, Depends(require_admin)]
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=180)]
Notes = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]
BodyText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=20000)]
Username = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_.@-]+$")]
ItemStatus = Literal["draft", "in_review", "rejected", "approved", "scheduled", "published"]
ReviewStatus = Literal["pending", "approved", "rejected"]
PageLimit = Annotated[int, Query(ge=1, le=100)]
PageOffset = Annotated[int, Query(ge=0)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Login(Input):
    username: Username
    password: str = Field(min_length=1, max_length=256)


class MemberInput(Input):
    username: Username
    name: ShortText
    password: str = Field(min_length=12, max_length=256)
    role: Role


class ActiveInput(Input):
    active: bool


class MemberUpdate(ActiveInput):
    role: Role | None = None


class Draft(Input):
    title: ShortText
    body: BodyText = ""
    source_url: HttpUrl | None = None


class CreateContent(Draft):
    topic: ShortText
    product: ShortText
    audience: ShortText


class SaveDraft(Draft):
    base_version_id: int = Field(gt=0)


class ReviewInput(Input):
    decision: Literal["approved", "rejected"]
    note: Notes = ""


class ScheduleInput(Input):
    scheduled_at: AwareDatetime


class ReceiptInput(Input):
    status: Literal["published", "failed", "unconfirmed"]
    receipt_url: HttpUrl | None = None
    published_at: AwareDatetime | None = None
    note: Notes = ""


class ChannelInput(Input):
    name: ShortText


class RuleInput(Input):
    blocked_terms: list[ShortText] = Field(max_length=100)


class RulePreview(RuleInput):
    sample: BodyText = Field(min_length=1)


class ReferenceInput(Input):
    title: ShortText
    url: HttpUrl
    scope: ShortText
    effective_on: date


class MetricsInput(Input):
    report_date: date
    impressions: int = Field(ge=0, le=10**12)
    clicks: int = Field(ge=0, le=10**12)
    conversions: int = Field(ge=0, le=10**12)
    source: ShortText


@identity_router.post("/login")
def login(payload: Login, request: Request, response: Response):
    token = sign_in(payload.username, payload.password)
    previous = request.cookies.get(SESSION_COOKIE)
    if previous:
        sign_out(previous)
    response.set_cookie(SESSION_COOKIE, token, max_age=SESSION_SECONDS, httponly=True, samesite="strict", secure=request.url.scheme == "https")
    return {"authenticated": True}


@identity_router.get("/me")
def session_member(member: CurrentMember):
    return member


@identity_router.post("/logout", status_code=204)
def logout(response: Response, token: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None):
    if token:
        sign_out(token)
    response.delete_cookie(SESSION_COOKIE)


@editorial_router.get("/overview")
def overview(member: CurrentMember):
    counts = database.query_as_dicts(
        """SELECT status, COUNT(*) AS count FROM editorial_versions v
           WHERE NOT EXISTS (SELECT 1 FROM editorial_versions WHERE script_id=v.script_id AND id>v.id)
           GROUP BY status"""
    )
    return {"counts": {row["status"]: row["count"] for row in counts}, "channel": editorial.current_channel(), "model_configured": editorial_tasks.model_configured(), "updated_at": database.query_one_dict("SELECT CURRENT_TIMESTAMP AS time")["time"], "member_id": member.id}


@editorial_router.get("/content")
def content_list(member: CurrentMember, status: ItemStatus | None = None, limit: PageLimit = 30, offset: PageOffset = 0, mine: bool = False):
    return editorial.list_items(status, limit, offset, member.id if mine else None)


@editorial_router.post("/content", status_code=201)
def content_create(payload: CreateContent, member: Operator):
    item_id = editorial.create_item(
        member, payload.topic, payload.product, payload.audience, payload.title, payload.body,
        str(payload.source_url) if payload.source_url else "",
    )
    return {"id": item_id}


@editorial_router.get("/content/{script_id}")
def content_detail(script_id: int, member: CurrentMember):
    return editorial.get_detail(script_id)


@editorial_router.post("/content/{script_id}/versions", status_code=201)
def content_version(script_id: int, payload: SaveDraft, member: Operator):
    return {"id": editorial.save_version(
        script_id, payload.base_version_id, member, payload.title, payload.body,
        str(payload.source_url) if payload.source_url else "",
    )}


@editorial_router.post("/versions/{version_id}/check")
def version_check(version_id: int, member: Operator):
    return editorial.run_check(version_id, member)


@editorial_router.post("/versions/{version_id}/submit", status_code=204)
def version_submit(version_id: int, member: Operator):
    editorial.submit_version(version_id, member)


@editorial_router.get("/reviews")
def reviews(member: CurrentMember, status: ReviewStatus | None = None, limit: PageLimit = 30, offset: PageOffset = 0, reviewer_id: int | None = None, submitted_on: date | None = None):
    return editorial.review_history(status, limit, offset, member, reviewer_id, submitted_on.isoformat() if submitted_on else None)


@editorial_router.post("/versions/{version_id}/decision", status_code=204)
def version_decision(version_id: int, payload: ReviewInput, member: Reviewer):
    if payload.decision == "rejected" and not payload.note:
        raise HTTPException(422, "请填写退回原因")
    editorial.decide_review(version_id, member, payload.decision, payload.note)


@editorial_router.post("/versions/{version_id}/schedule", status_code=204)
def version_schedule(version_id: int, payload: ScheduleInput, member: Publisher):
    editorial.schedule_version(version_id, member, payload.scheduled_at)


@editorial_router.get("/versions/{version_id}/export", response_class=PlainTextResponse)
def version_export(version_id: int, member: Publisher):
    conn = database._get_conn()
    with conn:
        eligible = conn.execute(
            """SELECT v.title, v.body FROM editorial_versions v JOIN editorial_publications p ON p.version_id = v.id
               WHERE v.id=? AND v.status IN ('scheduled', 'published')""", (version_id,)
        ).fetchone()
        if eligible is None:
            raise HTTPException(409, "完成排期后才可以导出已审版本")
        audit(conn, member.id, "publication_exported", version_id)
    return PlainTextResponse(f"{eligible[0]}\n\n{eligible[1]}\n", headers={"Content-Disposition": f'attachment; filename="mediaclaw-v{version_id}.txt"'})


@editorial_router.post("/versions/{version_id}/receipt", status_code=204)
def version_receipt(version_id: int, payload: ReceiptInput, member: Publisher):
    editorial.record_receipt(version_id, member, payload.status, payload.note, str(payload.receipt_url) if payload.receipt_url else "", payload.published_at)


@editorial_router.get("/performance")
def performance(member: CurrentMember, limit: PageLimit = 30, offset: PageOffset = 0, since: date | None = None, until: date | None = None):
    if since and until and since > until:
        raise HTTPException(422, "开始日期需早于或等于结束日期")
    return database.query_as_dicts(
        """SELECT v.id AS version_id, e.script_id, v.number, v.title, e.product, e.channel, p.published_at,
                  COUNT(m.report_date) AS samples, SUM(m.impressions) AS impressions, SUM(m.clicks) AS clicks,
                  SUM(m.conversions) AS conversions, MIN(m.report_date) AS first_report, MAX(m.report_date) AS last_report,
                  MAX(m.updated_at) AS updated_at
           FROM editorial_publications p JOIN editorial_versions v ON v.id = p.version_id
           JOIN editorial_items e ON e.script_id = v.script_id
           LEFT JOIN editorial_metrics m ON m.version_id=p.version_id AND m.report_date BETWEEN ? AND ?
           WHERE p.status='published' GROUP BY p.version_id ORDER BY p.published_at DESC, p.version_id DESC LIMIT ? OFFSET ?""",
        ((since or date.min).isoformat(), (until or date.max).isoformat(), limit, offset),
    )


@editorial_router.get("/versions/{version_id}/metrics")
def version_metrics(version_id: int, member: CurrentMember, limit: PageLimit = 30, offset: PageOffset = 0):
    return database.query_as_dicts(
        """SELECT m.report_date, m.impressions, m.clicks, m.conversions, m.source, m.updated_at, a.name AS recorded_by
           FROM editorial_metrics m JOIN editorial_members a ON a.id=m.recorded_by
           WHERE m.version_id=? ORDER BY m.report_date DESC LIMIT ? OFFSET ?""", (version_id, limit, offset),
    )


@editorial_router.put("/versions/{version_id}/metrics", status_code=204)
def metrics_upsert(version_id: int, payload: MetricsInput, member: Publisher):
    conn = database._get_conn()
    with conn:
        if not conn.execute("SELECT 1 FROM editorial_publications WHERE version_id=? AND status='published'", (version_id,)).fetchone():
            raise HTTPException(409, "请先登记该版本的发布回执")
        conn.execute(
            """INSERT INTO editorial_metrics (version_id, report_date, impressions, clicks, conversions, source, recorded_by)
               VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT(version_id, report_date) DO UPDATE SET
               impressions=excluded.impressions, clicks=excluded.clicks, conversions=excluded.conversions,
               source=excluded.source, recorded_by=excluded.recorded_by, updated_at=CURRENT_TIMESTAMP""",
            (version_id, payload.report_date.isoformat(), payload.impressions, payload.clicks, payload.conversions, payload.source, member.id),
        )
        audit(conn, member.id, "metrics_recorded", version_id)


@editorial_router.post("/content/{script_id}/generate", status_code=202)
def generate_version(script_id: int, member: Operator):
    return {"id": editorial_tasks.enqueue_generation(script_id, member)}


@editorial_router.get("/tasks/{task_id}")
def task_status(task_id: int, member: CurrentMember):
    return editorial_tasks.get_task(task_id, member)


@editorial_router.get("/tasks")
def tasks(member: CurrentMember, limit: PageLimit = 30, offset: PageOffset = 0):
    if member.role == "admin":
        return database.query_as_dicts("SELECT * FROM editorial_tasks ORDER BY id DESC LIMIT ? OFFSET ?", (limit, offset))
    return database.query_as_dicts("SELECT * FROM editorial_tasks WHERE requested_by = ? ORDER BY id DESC LIMIT ? OFFSET ?", (member.id, limit, offset))


@editorial_router.post("/tasks/{task_id}/retry", status_code=204)
def task_retry(task_id: int, member: CurrentMember):
    editorial_tasks.retry_task(task_id, member)


@editorial_router.get("/admin/members")
def members(member: Admin):
    return database.query_as_dicts("SELECT id, username, name, role, active FROM editorial_members ORDER BY id")


@editorial_router.post("/admin/members", status_code=201)
def member_create(payload: MemberInput, member: Admin):
    try:
        return {"id": create_member(payload.username, payload.name, payload.password, payload.role, member.id)}
    except IntegrityError as error:
        raise HTTPException(409, "登录账号已存在") from error


@editorial_router.patch("/admin/members/{member_id}", status_code=204)
def member_update(member_id: int, payload: MemberUpdate, member: Admin):
    if member.id == member_id:
        raise HTTPException(409, "不能变更当前登录账号状态")
    conn = database._get_conn()
    with conn:
        old = conn.execute("SELECT active, role FROM editorial_members WHERE id=?", (member_id,)).fetchone()
        if old is None:
            raise HTTPException(404, "找不到该成员")
        role = payload.role or old[1]
        conn.execute("UPDATE editorial_members SET active=?, role=? WHERE id=?", (payload.active, role, member_id))
        if not payload.active or role != old[1]:
            conn.execute("DELETE FROM editorial_sessions WHERE member_id = ?", (member_id,))
        if bool(old[0]) != payload.active:
            audit(conn, member.id, "member_enabled" if payload.active else "member_disabled", member_id)
        if role != old[1]:
            audit(conn, member.id, "member_role_updated", member_id)


@editorial_router.put("/admin/channel", status_code=204)
def channel_update(payload: ChannelInput, member: Admin):
    conn = database._get_conn()
    with conn:
        conn.execute("INSERT INTO editorial_channel VALUES (1, ?) ON CONFLICT(id) DO UPDATE SET name=excluded.name", (payload.name,))
        audit(conn, member.id, "channel_updated", 1)


@editorial_router.get("/admin/rules")
def rule_history(member: Admin):
    rows = database.query_as_dicts("SELECT id, blocked_terms, created_at FROM editorial_rule_sets ORDER BY id DESC LIMIT 30")
    for row in rows:
        row["blocked_terms"] = json.loads(row["blocked_terms"])
    return rows


@editorial_router.post("/admin/rules", status_code=201)
def rule_publish(payload: RuleInput, member: Admin):
    conn = database._get_conn()
    with conn:
        rule_id = conn.execute("INSERT INTO editorial_rule_sets (blocked_terms, author_id) VALUES (?, ?)", (json.dumps(payload.blocked_terms, ensure_ascii=False), member.id)).lastrowid
        audit(conn, member.id, "rules_published", rule_id)
    return {"id": rule_id}


@editorial_router.post("/admin/rules/preview")
def rule_preview(payload: RulePreview, member: Admin):
    return editorial.check_text(payload.sample, payload.blocked_terms, "custom-draft")


@editorial_router.get("/admin/audit")
def audit_history(member: Admin, limit: PageLimit = 50, offset: PageOffset = 0):
    return database.query_as_dicts(
        """SELECT a.id, a.action, a.resource_id, a.created_at, m.name AS actor FROM editorial_audit a
           JOIN editorial_members m ON m.id = a.actor_id ORDER BY a.id DESC LIMIT ? OFFSET ?""", (limit, offset)
    )


@editorial_router.get("/references")
def references(member: CurrentMember, limit: PageLimit = 50, offset: PageOffset = 0):
    sql = "SELECT id, title, url, scope, effective_on, active FROM editorial_references"
    if member.role != "admin":
        sql += " WHERE active=1 AND effective_on <= date('now')"
    return database.query_as_dicts(sql + " ORDER BY effective_on DESC, id DESC LIMIT ? OFFSET ?", (limit, offset))


@editorial_router.post("/admin/references", status_code=201)
def reference_create(payload: ReferenceInput, member: Admin):
    conn = database._get_conn()
    try:
        with conn:
            reference_id = conn.execute(
                "INSERT INTO editorial_references (title, url, scope, effective_on, created_by) VALUES (?, ?, ?, ?, ?)",
                (payload.title, str(payload.url), payload.scope, payload.effective_on.isoformat(), member.id),
            ).lastrowid
            audit(conn, member.id, "reference_registered", reference_id)
    except IntegrityError as error:
        raise HTTPException(409, "该资料链接已登记") from error
    return {"id": reference_id}


@editorial_router.patch("/admin/references/{reference_id}", status_code=204)
def reference_update(reference_id: int, payload: ActiveInput, member: Admin):
    conn = database._get_conn()
    with conn:
        if not conn.execute("UPDATE editorial_references SET active=? WHERE id=?", (payload.active, reference_id)).rowcount:
            raise HTTPException(404, "找不到该资料")
        audit(conn, member.id, "reference_enabled" if payload.active else "reference_retired", reference_id)
