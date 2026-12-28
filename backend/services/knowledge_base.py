import os
import json
import sqlite3
import struct
import threading
from typing import Optional
from loguru import logger
from models.config import settings

DB_PATH = os.environ.get("VECTOR_DB_PATH") or settings.VEC_DB_PATH


def get_embeddings(text: str) -> list[float]:
    from utils.embedding import get_embeddings as _get_embeddings
    return _get_embeddings(text)


def get_embedding_dim() -> int:
    from utils.embedding import get_embedding_dim
    return get_embedding_dim()


class KnowledgeBase:
    """RAG Product Knowledge Base with sqlite-vec"""

    def __init__(self, db_path: str = DB_PATH):
        self.db_path = db_path
        self._local = threading.local()
        self._init_db()

    def _get_conn(self) -> sqlite3.Connection:
        if not hasattr(self._local, 'conn') or self._local.conn is None:
            conn = sqlite3.connect(self.db_path)
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA busy_timeout=5000")
            try:
                import sqlite_vec
                conn.enable_load_extension(True)
                sqlite_vec.load(conn)
                conn.enable_load_extension(False)
            except ImportError:
                pass
            self._local.conn = conn
        return self._local.conn

    def _init_db(self):
        try:
            import sqlite_vec
        except ImportError:
            sqlite_vec = None

        conn = sqlite3.connect(self.db_path)
        if sqlite_vec:
            conn.enable_load_extension(True)
            sqlite_vec.load(conn)
            conn.enable_load_extension(False)
            logger.info("sqlite-vec loaded for knowledge base")

        conn.executescript("""
            CREATE TABLE IF NOT EXISTS knowledge_docs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                content TEXT NOT NULL,
                category TEXT,
                tags TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS knowledge_embeddings (
                id INTEGER PRIMARY KEY,
                doc_id INTEGER,
                embedding BLOB,
                FOREIGN KEY (doc_id) REFERENCES knowledge_docs(id)
            );
        """)
        conn.close()

    def add_document(self, title: str, content: str, category: str = "general", tags: list[str] = None) -> int:
        conn = sqlite3.connect(self.db_path)
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO knowledge_docs (title, content, category, tags) VALUES (?, ?, ?, ?)",
            (title, content, category, json.dumps(tags or [])),
        )
        doc_id = cur.lastrowid

        embedding = get_embeddings(content)
        emb_bytes = struct.pack(f"{len(embedding)}f", *embedding)
        cur.execute(
            "INSERT INTO knowledge_embeddings (id, doc_id, embedding) VALUES (?, ?, ?)",
            (doc_id, doc_id, emb_bytes),
        )
        conn.commit()
        conn.close()
        logger.info(f"Added knowledge doc id={doc_id} title={title}")
        return doc_id

    def search(self, query: str, top_k: int = 5) -> list[dict]:
        """Search knowledge base by query text"""
        query_vec = get_embeddings(query)
        vec_bytes = struct.pack(f"{len(query_vec)}f", *query_vec)
        conn = self._get_conn()

        try:
            cur = conn.execute(
                """SELECT d.id, d.title, d.content, d.category, d.tags,
                          vec_distance_cosine(e.embedding, ?) AS distance
                   FROM knowledge_docs d
                   JOIN knowledge_embeddings e ON d.id = e.doc_id
                   ORDER BY distance ASC
                   LIMIT ?""",
                (vec_bytes, top_k),
            )
            rows = cur.fetchall()
            return [
                {
                    "id": row[0],
                    "title": row[1],
                    "content": row[2],
                    "category": row[3],
                    "tags": row[4],
                    "score": 1 - row[5],
                }
                for row in rows
            ]
        except Exception:
            cur = conn.execute("SELECT id, title, content, category, tags FROM knowledge_docs")
            docs = [
                {"id": row[0], "title": row[1], "content": row[2], "category": row[3], "tags": row[4]}
                for row in cur.fetchall()
            ]

            if not docs:
                return []

            results = []
            for doc in docs:
                cur2 = conn.execute("SELECT embedding FROM knowledge_embeddings WHERE doc_id = ?", (doc["id"],))
                row = cur2.fetchone()
                if not row:
                    continue
                emb_bytes = row[0]
                emb = list(struct.unpack(f"{len(query_vec)}f", emb_bytes))
                dot = sum(a * b for a, b in zip(query_vec, emb))
                results.append({"score": dot, **doc})

            results.sort(key=lambda x: x["score"], reverse=True)
            return results[:top_k]

    def get_all_documents(self) -> list[dict]:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        cur.execute("SELECT id, title, category, tags, created_at FROM knowledge_docs ORDER BY created_at DESC")
        docs = [dict(row) for row in cur.fetchall()]
        conn.close()
        return docs

    def delete_document(self, doc_id: int) -> bool:
        conn = sqlite3.connect(self.db_path)
        conn.execute("DELETE FROM knowledge_docs WHERE id = ?", (doc_id,))
        conn.execute("DELETE FROM knowledge_embeddings WHERE doc_id = ?", (doc_id,))
        conn.commit()
        conn.close()
        return True

    def seed_default(self):
        """Seed default pharma compliance knowledge base documents"""
        defaults = [
            {
                "title": "药品广告审查发布标准要点",
                "content": "根据《药品广告审查发布标准》，药品广告必须真实、合法，不得含有虚假内容。重点要求：1）药品广告须经药品监督管理部门审批，取得药品广告批准文号；2）非药品广告不得涉及药品宣传；3）处方药不得在大众传播媒介发布广告；4）药品广告内容须以国务院药品监督管理部门批准的说明书为准；5）不得含有不科学的表示功效的断言或保证；6）不得利用国家机关、医药科研单位、学术机构或专家、医生、患者的名义和形象作证明。",
                "category": "compliance",
                "tags": ["药品广告", "审查标准", "合规"],
            },
            {
                "title": "广告法医药相关条款摘要",
                "content": "《广告法》对医药广告的约束：第十五条：处方药不得在大众传播媒介发布广告，已在批准的医学药学专业刊物上发布的除外。第十六条：医疗、药品、医疗器械广告不得含有：表示功效、安全性的断言或保证；说明治愈率或有效率；与其他药品、医疗器械的功效和安全性比较；利用广告代言人作推荐、证明。第十七条：除医疗、药品、医疗器械广告外，其他广告不得涉及疾病治疗功能，不得使用医疗用语或易与药品混淆的用语。第十八条：保健食品广告不得表示疾病治疗功能，不得声称具有保健功能之外的功能。",
                "category": "compliance",
                "tags": ["广告法", "处方药", "OTC", "保健食品"],
            },
            {
                "title": "OTC与处方药宣传边界",
                "content": "OTC（非处方药）与处方药在新媒体宣传中的边界：1）OTC药品可在大众媒体发布广告，但须经审批，内容以说明书为准；2）处方药仅限在医学药学专业刊物发布广告，不得面向公众宣传；3）新媒体（抖音、小红书、视频号等）属于大众传播媒介，处方药不得在这些平台发布广告；4）疾病科普内容不等于药品广告，但不得变相推荐处方药；5）OTC药品宣传必须标注'请按药品说明书或在药师指导下购买和使用'的忠告语；6）不得以患者故事、用药体验等形式变相宣传处方药。",
                "category": "compliance",
                "tags": ["OTC", "处方药", "宣传边界", "新媒体"],
            },
            {
                "title": "医药内容常见违禁词清单",
                "content": "医药新媒体内容创作中必须避免的违禁词和表达：绝对化用语：最、最佳、最好、最强、第一、唯一、顶级、100%、彻底、根治、包治、药到病除。疗效承诺：治愈率XX%、有效率XX%、保证治愈、无效退款、XX天见效、立即见效、速效。权威背书：国家级、获奖、权威认证、专家推荐、名医推荐、国家XX机构推荐。处方药相关：处方药购买、处方药代购、处方药出售、不用处方。不当暗示：替代药品、代替手术、免手术、不用住院。保健品相关：治疗XX病、替代药物、药品功效。正确做法：使用'辅助'、'有助于'、'可能'、'建议咨询医生'等审慎表达。",
                "category": "compliance",
                "tags": ["违禁词", "绝对化用语", "疗效承诺", "内容创作"],
            },
            {
                "title": "医药内容创作合规指南",
                "content": "医药新媒体内容创作合规要点：1）内容定位：以健康科普为主，药品信息为辅，避免直接推销；2）科学性：引用数据须标明出处，不编造研究数据，不曲解研究结果；3）患者隐私：不得泄露患者个人信息、病历资料，患者故事须脱敏处理；4）平台合规：各平台对医疗健康内容有特殊审核规则，发布前须了解平台政策；5）免责声明：科普内容不构成医疗建议，须提示'如有不适请及时就医'；6）广告标识：商业推广内容须明确标注'广告'或'推广'；7）季节性内容：可结合节气做健康科普，但不得借机暗示药品疗效；8）互动管理：评论区不得出现处方药购买引导，发现须及时删除。",
                "category": "compliance",
                "tags": ["合规指南", "内容创作", "患者隐私", "免责声明"],
            },
            {
                "title": "药品信息标示规范",
                "content": "药品宣传中必须正确标示的信息：1）药品通用名称；2）适应症或功能主治——须与批准说明书一致，不得扩大；3）禁忌症——须标注'请仔细阅读说明书并在医师指导下使用'；4）不良反应——不得隐瞒已知不良反应；5）药品批准文号——国药准字H/Z/S等；6）生产企业信息。OTC药品额外要求：须标注'请按药品说明书或在药师指导下购买和使用'。不得出现的内容：与其他药品比较、利用科研单位或专家名义保证、含有'安全无毒副作用'等不科学表述。",
                "category": "compliance",
                "tags": ["药品标示", "说明书", "不良反应", "批准文号"],
            },
        ]
        for doc in defaults:
            try:
                self.add_document(doc["title"], doc["content"], doc["category"], doc["tags"])
            except Exception:
                pass


# 全局实例
knowledge_base = KnowledgeBase()
