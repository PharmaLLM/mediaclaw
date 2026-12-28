import json
from datetime import UTC, datetime
from sqlite3 import IntegrityError

from fastapi import HTTPException

from models.database import database
from services.editorial_identity import Member, audit
from services.guardrails import guardrails


ITEMS_SQL = """
SELECT e.script_id AS id, e.owner_id, m.name AS owner, t.topic, e.product, e.audience, e.channel,
       v.id AS version_id, v.number, v.title, v.status, v.created_at, p.scheduled_at, p.published_at,
       r.note AS review_note
FROM editorial_items e JOIN content_scripts s ON s.id = e.script_id
JOIN content_topics t ON t.id = s.topic_id JOIN editorial_members m ON m.id = e.owner_id
JOIN editorial_versions v ON v.script_id = e.script_id
LEFT JOIN editorial_publications p ON p.version_id = v.id
LEFT JOIN editorial_reviews r ON r.version_id = v.id
WHERE v.id = (SELECT MAX(id) FROM editorial_versions WHERE script_id = e.script_id)
"""


def current_channel() -> str | None:
    row = database.query_one_dict("SELECT name FROM editorial_channel WHERE id = 1")
    return row["name"] if row else None


def list_items(status: str | None, limit: int, offset: int, owner_id: int | None = None) -> list[dict]:
    sql = ITEMS_SQL
    params = []
    if status:
        sql += " AND v.status = ?"
        params.append(status)
    if owner_id is not None:
        sql += " AND e.owner_id = ?"
        params.append(owner_id)
    return database.query_as_dicts(sql + " ORDER BY v.id DESC LIMIT ? OFFSET ?", (*params, limit, offset))


def get_item(script_id: int) -> dict:
    item = database.query_one_dict(ITEMS_SQL + " AND e.script_id = ?", (script_id,))
    if item is None:
        raise HTTPException(404, "找不到该内容")
    return item


def get_owned_item(script_id: int, member: Member) -> dict:
    item = get_item(script_id)
    if item["owner_id"] != member.id:
        raise HTTPException(403, "仅内容负责人可以编辑或送审")
    return item


def get_detail(script_id: int) -> dict:
    item = get_item(script_id)
    item["versions"] = database.query_as_dicts(
        """SELECT v.*, c.rule_version, c.result AS check_result, c.checked_at,
                  r.submitted_at, r.decided_at, r.decision, r.note AS review_note, m.name AS reviewer,
                  p.status AS publication_status, p.scheduled_at, p.receipt_url, p.published_at,
                  p.note AS publication_note, ref.title AS reference_title, ref.scope AS reference_scope,
                  ref.effective_on AS reference_effective_on, ref.active AS reference_active
           FROM editorial_versions v LEFT JOIN editorial_checks c ON c.version_id = v.id
           LEFT JOIN editorial_reviews r ON r.version_id = v.id
           LEFT JOIN editorial_members m ON m.id = r.reviewer_id
           LEFT JOIN editorial_publications p ON p.version_id = v.id
           LEFT JOIN editorial_references ref ON ref.url = v.source_url
           WHERE v.script_id = ? ORDER BY v.number DESC""", (script_id,)
    )
    for version in item["versions"]:
        version["check_result"] = json.loads(version["check_result"]) if version["check_result"] else None
    return item


def create_item(member: Member, topic: str, product: str, audience: str, title: str, body: str, source_url: str) -> int:
    channel = current_channel()
    if not channel:
        raise HTTPException(409, "请先由管理员配置试点渠道")
    conn = database._get_conn()
    with conn:
        topic_id = conn.execute("INSERT INTO content_topics (topic, platform) VALUES (?, ?)", (topic, channel)).lastrowid
        script_id = conn.execute(
            "INSERT INTO content_scripts (topic_id, title, content, platform) VALUES (?, ?, ?, ?)",
            (topic_id, title, body, channel),
        ).lastrowid
        conn.execute("INSERT INTO editorial_items VALUES (?, ?, ?, ?, ?)", (script_id, member.id, product, audience, channel))
        insert_version(conn, script_id, 1, member.id, title, body, source_url)
    return script_id


def insert_version(conn, script_id: int, number: int, author_id: int, title: str, body: str, source_url: str, generated_by: str = "") -> int:
    return conn.execute(
        """INSERT INTO editorial_versions (script_id, number, title, body, source_url, author_id, generated_by)
           VALUES (?, ?, ?, ?, ?, ?, ?)""", (script_id, number, title, body, source_url, author_id, generated_by)
    ).lastrowid


def save_version(script_id: int, base_version_id: int, member: Member, title: str, body: str, source_url: str) -> int:
    item = get_owned_item(script_id, member)
    if item["version_id"] != base_version_id or item["status"] not in {"draft", "rejected", "approved", "published"}:
        raise HTTPException(409, "内容已更新或正在待审、排期，请刷新后继续")
    conn = database._get_conn()
    with conn:
        try:
            transition(conn, base_version_id, item["status"], item["status"], latest=True)
            version_id = insert_version(conn, script_id, item["number"] + 1, member.id, title, body, source_url)
        except IntegrityError as error:
            raise HTTPException(409, "内容已更新，请刷新后继续") from error
    return version_id


def get_version(version_id: int) -> dict:
    version = database.query_one_dict("SELECT * FROM editorial_versions WHERE id = ?", (version_id,))
    if version is None:
        raise HTTPException(404, "找不到该版本")
    return version


def run_check(version_id: int, member: Member) -> dict:
    version = get_version(version_id)
    item = get_owned_item(version["script_id"], member)
    if version["status"] != "draft" or item["version_id"] != version_id:
        raise HTTPException(409, "预审只适用于当前草稿")
    if not version["body"]:
        raise HTTPException(422, "请先保存正文")
    text = f'{version["title"]}\n{version["body"]}'
    rules = database.query_one_dict("SELECT id, blocked_terms FROM editorial_rule_sets ORDER BY id DESC LIMIT 1")
    result = check_text(text, json.loads(rules["blocked_terms"]) if rules else [], f'custom-{rules["id"]}' if rules else "custom")
    rule_version = f'built-in-1 / {rules["id"] if rules else 0}'
    conn = database._get_conn()
    with conn:
        conn.execute(
            """INSERT INTO editorial_checks (version_id, rule_version, result) VALUES (?, ?, ?)
               ON CONFLICT(version_id) DO UPDATE SET rule_version=excluded.rule_version,
                   result=excluded.result, checked_at=CURRENT_TIMESTAMP""",
            (version_id, rule_version, json.dumps(result, ensure_ascii=False)),
        )
    return result


def check_text(text: str, blocked_terms: list[str], rule_id: str) -> dict:
    result = guardrails._post_checker.check_rules(text).to_dict()
    del result["modified_text"]
    normalized = text.casefold()
    for term in blocked_terms:
        if term.casefold() in normalized:
            result["violations"].append({"rule_id": rule_id, "matched": term, "description": "命中内部禁用词"})
            result.update(passed=False, severity="high", reason="命中内部禁用词")
    return result


def transition(conn, version_id: int, current: str, target: str, *, latest: bool = False):
    sql = "UPDATE editorial_versions SET status = ? WHERE id = ? AND status = ?"
    if latest:
        sql += " AND NOT EXISTS (SELECT 1 FROM editorial_versions newer WHERE newer.script_id = editorial_versions.script_id AND newer.id > editorial_versions.id)"
    if not conn.execute(sql, (target, version_id, current)).rowcount:
        raise HTTPException(409, "当前版本状态已变化，请刷新后继续")


def submit_version(version_id: int, member: Member):
    version = get_version(version_id)
    get_owned_item(version["script_id"], member)
    conn = database._get_conn()
    with conn:
        transition(conn, version_id, "draft", "in_review", latest=True)
        if not conn.execute("SELECT 1 FROM editorial_checks WHERE version_id = ?", (version_id,)).fetchone():
            raise HTTPException(409, "送审前请先运行规则预审")
        conn.execute("INSERT INTO editorial_reviews (version_id, submitted_by) VALUES (?, ?)", (version_id, member.id))
        audit(conn, member.id, "review_submitted", version_id)


def decide_review(version_id: int, member: Member, decision: str, note: str):
    conn = database._get_conn()
    with conn:
        transition(conn, version_id, "in_review", decision, latest=True)
        if decision == "approved":
            check = conn.execute("SELECT result FROM editorial_checks WHERE version_id = ?", (version_id,)).fetchone()
            if not json.loads(check[0])["passed"]:
                raise HTTPException(409, "请退回修改。该版本存在规则拦截项")
        conn.execute(
            """UPDATE editorial_reviews SET decision = ?, note = ?, reviewer_id = ?, decided_at = CURRENT_TIMESTAMP
               WHERE version_id = ?""", (decision, note, member.id, version_id)
        )
        audit(conn, member.id, f"review_{decision}", version_id)


def review_history(status: str | None, limit: int, offset: int, member: Member, reviewer_id: int | None, submitted_on: str | None) -> list[dict]:
    sql = """SELECT r.*, v.script_id, v.number, v.title, v.status, author.name AS submitter, reviewer.name AS reviewer
             FROM editorial_reviews r JOIN editorial_versions v ON v.id = r.version_id
             JOIN editorial_members author ON author.id = r.submitted_by
             LEFT JOIN editorial_members reviewer ON reviewer.id = r.reviewer_id WHERE 1 = 1"""
    params = []
    if member.role == "operator":
        sql += " AND r.submitted_by = ?"
        params.append(member.id)
    if status:
        sql += " AND COALESCE(r.decision, 'pending') = ?"
        params.append(status)
    if reviewer_id is not None:
        sql += " AND r.reviewer_id = ?"
        params.append(reviewer_id)
    if submitted_on is not None:
        sql += " AND date(r.submitted_at) = ?"
        params.append(submitted_on)
    return database.query_as_dicts(sql + " ORDER BY r.submitted_at DESC, r.version_id DESC LIMIT ? OFFSET ?", (*params, limit, offset))


def schedule_version(version_id: int, member: Member, scheduled_at: datetime):
    conn = database._get_conn()
    with conn:
        transition(conn, version_id, "approved", "scheduled", latest=True)
        conn.execute(
            "INSERT INTO editorial_publications (version_id, scheduled_at, scheduled_by) VALUES (?, ?, ?)",
            (version_id, scheduled_at.astimezone(UTC).isoformat(), member.id),
        )
        audit(conn, member.id, "publication_scheduled", version_id)


def record_receipt(version_id: int, member: Member, status: str, note: str, url: str, published_at: datetime | None):
    if status == "published" and (not url or published_at is None):
        raise HTTPException(422, "请填写发布链接和发布时间")
    if status != "published" and not note:
        raise HTTPException(422, "请记录原因或待核对事项")
    conn = database._get_conn()
    with conn:
        if status == "published":
            transition(conn, version_id, "scheduled", "published", latest=True)
        changed = conn.execute(
            """UPDATE editorial_publications SET status=?, receipt_url=?, published_at=?, note=?, updated_at=CURRENT_TIMESTAMP
               WHERE version_id=? AND status <> 'published'""",
            (status, url, published_at.astimezone(UTC).isoformat() if published_at else None, note, version_id),
        ).rowcount
        if not changed:
            raise HTTPException(409, "该版本尚未排期或发布回执已确认")
        audit(conn, member.id, f"publication_{status}", version_id)
