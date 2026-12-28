import os
import sqlite3
import tempfile
import time
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient


class EditorialFlowTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = cls.enterClassContext(tempfile.TemporaryDirectory())
        cls.enterClassContext(patch.dict(os.environ, {
            "DB_PATH": str(Path(directory) / "business.db"),
            "VEC_DB_PATH": str(Path(directory) / "vectors.db"),
            "VECTOR_DB_PATH": str(Path(directory) / "vectors.db"),
            "API_KEY": "",
            "BASE_URL": "",
        }))
        from main import app
        from models.editorial_migrations import migrate_editorial
        from services.content_factory import content_factory_db
        from services.editorial_identity import create_member

        cls.app = app
        cls.old_topic = content_factory_db.add_topic("旧库里的选题")
        migrate_editorial()
        migrate_editorial()
        cls.password = "synthetic-local-password"
        create_member("admin", "平台管理员", cls.password, "admin")
        cls.operator_id = create_member("operator", "内容运营", cls.password, "operator")
        cls.reviewer_id = create_member("reviewer", "合规审核", cls.password, "reviewer")
        create_member("publisher", "渠道发布", cls.password, "publisher")

    def login(self, client, role):
        response = client.post("/api/session/login", json={"username": role, "password": self.password})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertIn("HttpOnly", response.headers["set-cookie"])

    def create_draft(self, client, body, source_url=None):
        response = client.post("/api/editorial/content", json={
            "topic": "合成测试选题", "product": "试点用品", "audience": "公众", "title": "合成测试稿", "body": body, "source_url": source_url,
        })
        self.assertEqual(response.status_code, 201, response.text)
        item_id = response.json()["id"]
        item = client.get(f"/api/editorial/content/{item_id}").json()
        self.assertEqual(item["owner_id"], self.operator_id)
        self.assertEqual(item["versions"][0]["body"], body)
        return item_id, item["version_id"]

    def test_review_and_publication_survive_a_new_session(self):
        with TestClient(self.app) as client:
            self.assertEqual(client.get("/api/ready").status_code, 200)
            self.assertEqual(client.get("/api/editorial/content").status_code, 401)
            self.login(client, "admin")
            self.assertEqual(client.put("/api/editorial/admin/channel", json={"name": "试点渠道"}).status_code, 204)
            preview = client.post("/api/editorial/admin/rules/preview", json={"blocked_terms": ["合成禁用词"], "sample": "测试合成禁用词"})
            self.assertFalse(preview.json()["passed"])
            self.assertEqual(client.get("/api/editorial/admin/rules").json(), [])
            self.assertEqual(client.post("/api/editorial/admin/rules", json={"blocked_terms": ["合成禁用词"]}).status_code, 201)
            source_url = "https://example.com/synthetic/reference"
            source = client.post("/api/editorial/admin/references", json={"title": "合成资料", "url": source_url, "scope": "草稿验收", "effective_on": "2020-01-01"})
            self.assertEqual(source.status_code, 201, source.text)
            self.assertTrue(any(topic["id"] == self.old_topic for topic in client.get("/api/content/topics").json()["data"]))

            legacy = client.post("/api/approval/submit", json={"description": "合成系统审批", "risk_level": "medium"})
            legacy_id = legacy.json()["data"]["id"]
            self.assertEqual(client.post("/api/approval/approve", json={"request_id": legacy_id}).status_code, 200)
            self.assertEqual(client.get("/api/approval/history").json()["data"][0]["resolved_by"], "admin")

            self.login(client, "operator")
            self.assertEqual(client.get("/api/editorial/admin/members").status_code, 403)
            self.assertEqual(client.get("/api/content/topics").status_code, 403)
            self.assertEqual(client.get("/api/editorial/references").json()[0]["title"], "合成资料")
            item_id, first = self.create_draft(client, "这是一条带合成禁用词的样本。", source_url)
            self.assertEqual(client.post(f"/api/editorial/versions/{first}/submit").status_code, 409)
            self.assertFalse(client.post(f"/api/editorial/versions/{first}/check").json()["passed"])
            self.assertEqual(client.post(f"/api/editorial/versions/{first}/submit").status_code, 204)
            self.assertEqual(client.post(f"/api/editorial/versions/{first}/decision", json={"decision": "approved"}).status_code, 403)

            self.login(client, "reviewer")
            first_path = f"/api/editorial/versions/{first}"
            self.assertEqual(client.post(first_path + "/decision", json={"decision": "approved"}).status_code, 409)
            self.assertEqual(client.post(first_path + "/decision", json={"decision": "rejected", "note": "删除禁用词"}).status_code, 204)

            self.login(client, "operator")
            edit = client.post(f"/api/editorial/content/{item_id}/versions", json={
                "base_version_id": first, "title": "合成测试稿修订", "body": "本段仅供软件流程验证。",
            })
            self.assertEqual(edit.status_code, 201, edit.text)
            second = edit.json()["id"]
            second_path = f"/api/editorial/versions/{second}"
            self.assertTrue(client.post(second_path + "/check").json()["passed"])
            self.assertEqual(client.post(second_path + "/submit").status_code, 204)

            self.login(client, "publisher")
            schedule = {"scheduled_at": "2027-01-08T10:00:00+08:00"}
            self.assertEqual(client.post(second_path + "/schedule", json=schedule).status_code, 409)
            self.login(client, "reviewer")
            self.assertEqual(client.post(second_path + "/decision", json={"decision": "approved"}).status_code, 204)

            self.login(client, "publisher")
            self.assertEqual(client.post(second_path + "/schedule", json=schedule).status_code, 204)
            self.assertIn("合成测试稿修订", client.get(second_path + "/export").text)
            self.assertEqual(client.post(second_path + "/receipt", json={"status": "unconfirmed", "note": "等待渠道核对"}).status_code, 204)
            self.assertEqual(client.post(second_path + "/receipt", json={
                "status": "published", "receipt_url": "https://example.com/synthetic/1", "published_at": "2027-01-08T11:00:00+08:00",
            }).status_code, 204)
            self.assertIsNone(client.get("/api/editorial/performance").json()[0]["impressions"])
            metric = {"report_date": "2027-01-08", "impressions": 0, "clicks": 0, "conversions": 0, "source": "合成渠道报表"}
            self.assertEqual(client.put(second_path + "/metrics", json=metric).status_code, 204)
            self.assertEqual(client.get("/api/editorial/performance").json()[0]["impressions"], 0)
            self.assertEqual(client.put(second_path + "/metrics", json={**metric, "impressions": 100, "clicks": 12}).status_code, 204)
            report = client.get("/api/editorial/performance?since=2027-01-08&until=2027-01-08").json()[0]
            self.assertEqual((report["samples"], report["impressions"], report["clicks"]), (1, 100, 12))
            self.assertIsNone(client.get("/api/editorial/performance?until=2027-01-07").json()[0]["impressions"])
            self.assertEqual(client.post("/api/session/logout").status_code, 204)

        with tempfile.TemporaryDirectory() as restore_dir:
            with sqlite3.connect(os.environ["DB_PATH"]) as source_db, sqlite3.connect(Path(restore_dir) / "restored.db") as restored:
                source_db.backup(restored)
                self.assertEqual(restored.execute("PRAGMA integrity_check").fetchone()[0], "ok")
                self.assertEqual(restored.execute("SELECT status FROM editorial_publications WHERE version_id=?", (second,)).fetchone()[0], "published")
                self.assertEqual(restored.execute("SELECT clicks FROM editorial_metrics WHERE version_id=?", (second,)).fetchone()[0], 12)

        with TestClient(self.app) as client:
            self.login(client, "reviewer")
            detail = client.get(f"/api/editorial/content/{item_id}").json()
            self.assertEqual(detail["status"], "published")
            self.assertEqual(detail["versions"][0]["publication_status"], "published")
            self.assertEqual(detail["versions"][1]["review_note"], "删除禁用词")
            history = client.get(f"/api/editorial/reviews?reviewer_id={self.reviewer_id}").json()
            self.assertEqual({row["decision"] for row in history if row["script_id"] == item_id}, {"rejected", "approved"})

            self.login(client, "operator")
            revision = client.post(f"/api/editorial/content/{item_id}/versions", json={
                "base_version_id": second, "title": "发布后的新版", "body": "需要重新审核。",
            }).json()["id"]
            self.assertEqual(client.get(f"/api/editorial/content/{item_id}").json()["status"], "draft")
            self.login(client, "publisher")
            self.assertEqual(client.post(f"/api/editorial/versions/{revision}/schedule", json=schedule).status_code, 409)
            self.login(client, "admin")
            self.assertEqual(client.patch(f"/api/editorial/admin/references/{source.json()['id']}", json={"active": False}).status_code, 204)
            self.login(client, "reviewer")
            self.assertEqual(client.get("/api/editorial/references").json(), [])
            historical = client.get(f"/api/editorial/content/{item_id}").json()["versions"][-1]
            self.assertEqual((historical["reference_title"], historical["reference_active"]), ("合成资料", 0))

    def test_worker_records_generated_version_and_api_registrations_are_unique(self):
        from models.config import settings
        from services.content_intelligence.content_generator import content_generator

        paths = Counter((route.path, method) for route in self.app.routes for method in getattr(route, "methods", ()))
        self.assertFalse([route for route, count in paths.items() if count > 1])
        with TestClient(self.app) as client:
            self.login(client, "admin")
            self.assertEqual(client.put("/api/editorial/admin/channel", json={"name": "试点渠道"}).status_code, 204)
            self.login(client, "operator")
            item_id, _ = self.create_draft(client, "初始草稿。")
            endpoint = f"/api/editorial/content/{item_id}/generate"
            self.assertEqual(client.post(endpoint).status_code, 409)
            mock_generator = AsyncMock(return_value={"content": "由测试替身提供的新草稿。"})
            with patch.object(settings, "API_KEY", "synthetic-config"), patch.object(settings, "BASE_URL", "https://example.com"), patch.object(content_generator, "generate_content", mock_generator):
                task = client.post(endpoint)
                self.assertEqual(task.status_code, 202, task.text)
                task_url = f"/api/editorial/tasks/{task.json()['id']}"
                deadline = time.monotonic() + 6
                while time.monotonic() < deadline:
                    status = client.get(task_url).json()
                    if status["status"] in {"completed", "failed"}:
                        break
                    time.sleep(0.1)
                self.assertEqual(status["status"], "completed", status)
                mock_generator.assert_awaited_once()
            detail = client.get(f"/api/editorial/content/{item_id}").json()
            self.assertEqual(detail["version_id"], status["result_version_id"])
            self.assertEqual(detail["versions"][0]["body"], "由测试替身提供的新草稿。")
