import asyncio

from fastapi import HTTPException

from models.config import settings
from models.database import database
from services.editorial import get_item, get_owned_item, get_version, insert_version
from services.editorial_identity import Member


def model_configured() -> bool:
    return bool(settings.BASE_URL and settings.API_KEY and settings.API_KEY != "sk-xxx")


def enqueue_generation(script_id: int, member: Member) -> int:
    if not model_configured():
        raise HTTPException(409, "模型未配置，仍可手动编辑并保存草稿")
    item = get_owned_item(script_id, member)
    if item["status"] != "draft":
        raise HTTPException(409, "仅当前草稿可生成 AI 版本")
    conn = database._get_conn()
    with conn:
        cursor = conn.execute(
            """INSERT INTO editorial_tasks (script_id, requested_by, base_version_id) SELECT ?, ?, ?
               WHERE NOT EXISTS (SELECT 1 FROM editorial_tasks WHERE base_version_id=? AND status IN ('queued', 'running'))""",
            (script_id, member.id, item["version_id"], item["version_id"]),
        )
        if cursor.rowcount:
            return cursor.lastrowid
        return conn.execute(
            "SELECT id FROM editorial_tasks WHERE base_version_id=? AND status IN ('queued', 'running')", (item["version_id"],),
        ).fetchone()[0]


def get_task(task_id: int, member: Member) -> dict:
    task = database.query_one_dict("SELECT * FROM editorial_tasks WHERE id = ?", (task_id,))
    if task is None or (member.role != "admin" and task["requested_by"] != member.id):
        raise HTTPException(404, "找不到该任务")
    return task


def retry_task(task_id: int, member: Member):
    task = get_task(task_id, member)
    item = get_item(task["script_id"])
    if not model_configured() or item["status"] != "draft" or item["version_id"] != task["base_version_id"]:
        raise HTTPException(409, "请确认模型已配置，并在当前草稿重新发起生成")
    conn = database._get_conn()
    with conn:
        updated = conn.execute(
            "UPDATE editorial_tasks SET status='queued', error='', updated_at=CURRENT_TIMESTAMP WHERE id=? AND status='failed'",
            (task_id,),
        ).rowcount
        if not updated:
            raise HTTPException(409, "只有失败任务可以重试")


def fail_task(task_id: int, message: str):
    conn = database._get_conn()
    with conn:
        conn.execute(
            "UPDATE editorial_tasks SET status='failed', error=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
            (message, task_id),
        )


async def process_generation(task: dict):
    from services.content_intelligence.content_generator import content_generator

    version = get_version(task["base_version_id"])
    item = get_item(task["script_id"])
    if not model_configured():
        fail_task(task["id"], "模型未配置，可配置后重试")
        return
    if item["version_id"] != version["id"] or item["status"] != "draft":
        fail_task(task["id"], "原草稿已被修改或送审，请从当前草稿重新发起")
        return
    conn = database._get_conn()
    with conn:
        conn.execute(
            "UPDATE editorial_tasks SET status='running', attempts=attempts+1, updated_at=CURRENT_TIMESTAMP WHERE id=?",
            (task["id"],),
        )
    try:
        result = await asyncio.wait_for(content_generator.generate_content(item["topic"], platform=item["channel"]), timeout=120)
        content = result["content"].strip()
        if not content:
            fail_task(task["id"], "模型未生成内容，可重试或手动编辑")
            return
        with conn:
            current = conn.execute(
                """UPDATE editorial_versions SET status = status WHERE id=? AND status='draft'
                   AND NOT EXISTS (SELECT 1 FROM editorial_versions WHERE script_id=? AND id>?)""",
                (version["id"], item["id"], version["id"]),
            ).rowcount
            if not current:
                conn.execute(
                    "UPDATE editorial_tasks SET status='failed', error=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
                    ("原草稿已被修改或送审，请从当前草稿重新发起", task["id"]),
                )
                return
            result_id = insert_version(conn, item["id"], version["number"] + 1, task["requested_by"], version["title"], content, version["source_url"], settings.MODEL)
            conn.execute("UPDATE editorial_tasks SET status='completed', result_version_id=?, updated_at=CURRENT_TIMESTAMP WHERE id=?", (result_id, task["id"]))
    except TimeoutError:
        fail_task(task["id"], "模型请求超时，可以重试")
    except Exception:
        fail_task(task["id"], "生成失败，请检查模型服务或稍后重试")


async def run_editorial_tasks():
    conn = database._get_conn()
    with conn:
        conn.execute(
            """UPDATE editorial_tasks SET status='failed', error='服务重启，请确认后重试',
                   updated_at=CURRENT_TIMESTAMP WHERE status='running'"""
        )
    while True:
        task = database.query_one_dict("SELECT * FROM editorial_tasks WHERE status='queued' ORDER BY id LIMIT 1")
        if task:
            await process_generation(task)
        else:
            await asyncio.sleep(2)
