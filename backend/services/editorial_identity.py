import hashlib
import hmac
import secrets
import time
from dataclasses import dataclass
from typing import Annotated, Literal

from fastapi import Cookie, Depends, HTTPException

from models.database import database


Role = Literal["operator", "reviewer", "publisher", "admin"]
SESSION_COOKIE = "mediaclaw_session"
SESSION_SECONDS = 8 * 60 * 60


@dataclass(frozen=True)
class Member:
    id: int
    username: str
    name: str
    role: Role


def password_hash(password: str, salt: str | None = None) -> str:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=32768, r=8, p=1, maxmem=64 * 1024**2)
    return f"{salt}:{digest.hex()}"


def create_member(username: str, name: str, password: str, role: Role, actor_id: int | None = None) -> int:
    conn = database._get_conn()
    with conn:
        member_id = conn.execute(
            "INSERT INTO editorial_members (username, name, password_hash, role) VALUES (?, ?, ?, ?)",
            (username, name, password_hash(password), role),
        ).lastrowid
        if actor_id is not None:
            audit(conn, actor_id, "member_created", member_id)
    return member_id


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def sign_in(username: str, password: str) -> str:
    row = database.query_one_dict(
        "SELECT id, password_hash, active FROM editorial_members WHERE username = ?", (username,)
    )
    salt = row["password_hash"].split(":", 1)[0] if row else "0" * 32
    matches = hmac.compare_digest(password_hash(password, salt), row["password_hash"] if row else "")
    if not matches or not row["active"]:
        raise HTTPException(401, "账号或密码不正确")
    token = secrets.token_urlsafe(32)
    now = int(time.time())
    conn = database._get_conn()
    with conn:
        conn.execute("DELETE FROM editorial_sessions WHERE expires_at <= ?", (now,))
        conn.execute("INSERT INTO editorial_sessions VALUES (?, ?, ?)", (token_hash(token), row["id"], now + SESSION_SECONDS))
    return token


def sign_out(token: str):
    conn = database._get_conn()
    with conn:
        conn.execute("DELETE FROM editorial_sessions WHERE token_hash = ?", (token_hash(token),))


def require_member(token: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None) -> Member:
    row = database.query_one_dict(
        """SELECT m.id, m.username, m.name, m.role FROM editorial_sessions s
           JOIN editorial_members m ON m.id = s.member_id
           WHERE s.token_hash = ? AND s.expires_at > ? AND m.active = 1""",
        (token_hash(token), int(time.time())),
    ) if token else None
    if row is None:
        raise HTTPException(401, "请先登录")
    return Member(**row)


CurrentMember = Annotated[Member, Depends(require_member)]


def require_role(role: Role):
    def check(member: CurrentMember) -> Member:
        if member.role != role:
            raise HTTPException(403, "当前角色无权执行此操作")
        return member

    return check


require_admin = require_role("admin")


def audit(conn, actor_id: int, action: str, resource_id: int):
    conn.execute(
        "INSERT INTO editorial_audit (actor_id, action, resource_id) VALUES (?, ?, ?)",
        (actor_id, action, resource_id),
    )
