import time
import asyncio
from contextlib import asynccontextmanager, suppress
from fastapi import Depends, FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.docs import get_swagger_ui_html, get_swagger_ui_oauth2_redirect_html
from fastapi.responses import HTMLResponse
from loguru import logger

from models.config import settings
from models.database import database
from models.editorial_migrations import migrate_editorial
from models.schemas import api_tags_metadata
from services.triggers import TriggerScheduler
from services.editorial_identity import require_admin
from services.editorial_tasks import model_configured, run_editorial_tasks
from services.scheduler import scheduler
from api import get_all_routers
from api.editorial import editorial_router, identity_router

_start_time = time.time()
_trigger_scheduler = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _trigger_scheduler
    logger.info("MediaClaw 医药新媒体平台 starting...")

    migrate_editorial()
    _trigger_scheduler = TriggerScheduler()
    try:
        await _trigger_scheduler.check_all()
        logger.info(f"Trigger scheduler initialized: {len(_trigger_scheduler._triggers)} triggers")
    except Exception as e:
        logger.warning(f"Trigger scheduler start failed: {e}")

    await scheduler.scraper_scheduler.start()
    worker = asyncio.create_task(run_editorial_tasks())
    app.state.editorial_worker = worker
    try:
        logger.info("MediaClaw 医药新媒体平台 ready!")
        yield
    finally:
        worker.cancel()
        try:
            with suppress(asyncio.CancelledError):
                await worker
        finally:
            await scheduler.scraper_scheduler.stop()


app = FastAPI(
    title="MediaClaw 医药新媒体平台",
    description="""
## 🚀 MediaClaw 医药新媒体 AI 平台

面向医药企业的智能运营中台，覆盖**内容创作、合规审核、患者管理、竞品监控、药房运营、医生触达**六大核心业务场景。

### 核心能力

| 模块 | 说明 |
|:---|:---|
| 🤖 **AI Agent 协作** | 11 个专业 Agent + 统一路由器，支持意图识别、Tool Calling |
| 📊 **患者管理** | 患者互动分析、依从性追踪、随访 SOP、分群管理 |
| 📈 **内容优化** | 互动率监控、选题优化、发布时机建议 |
| 💊 **药房运营** | 库存预警、DTP 药房联动、补货计划 |
| 🎬 **内容工厂** | AI 生成医药科普文案、短视频脚本、多平台适配 |
| 🛡 **合规审核** | 广告法违禁词检测、处方药限制、医疗效果承诺检测 |
| 🧠 **知识库 RAG** | 医药法规、药品信息、临床指南检索 |
| 👨‍⚕️ **医生触达** | 医生画像、数字化拜访、学术内容推荐 |

### 架构特性

- **Supervisor + Specialist** 多 Agent 协作模式
- **四层记忆系统** (Working / Episodic / Semantic / Procedural)
- **SSE 流式响应** 支持打字机效果
- **全链路可观测** 延迟、错误率、Token 消耗追踪
- **声明式工作流引擎** (安全条件求值，非 eval)
- **数据驱动触发器** 自动检测业务异常
    """,
    version="0.2.0",
    openapi_tags=api_tags_metadata,
    docs_url=None,
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    contact={
        "name": "MediaClaw Team",
        "url": "https://github.com/mediaclaw",
    },
    license_info={
        "name": "MIT",
        "url": "https://opensource.org/licenses/MIT",
    },
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin for origin in settings.CORS_ORIGINS if origin != "*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(identity_router)
app.include_router(editorial_router)
for router, prefix_list in get_all_routers():
    for prefix in prefix_list or [""]:
        app.include_router(router, prefix=prefix, dependencies=[Depends(require_admin)])


@app.get("/", include_in_schema=False)
async def root():
    return {
        "service": "MediaClaw 医药新媒体平台",
        "version": "0.2.0",
        "docs": "/docs",
        "openapi": "/openapi.json",
    }


@app.get(
    "/api/health",
    tags=["health"],
    summary="系统健康检查",
    description="返回服务状态、版本、运行时间及 LLM 配置状态。",
)
def health_check():
    return {
        "status": "ok",
        "service": "MediaClaw 医药新媒体平台",
        "version": "0.2.0",
        "uptime_seconds": round(time.time() - _start_time, 1),
        "llm_configured": model_configured(),
    }


@app.get("/api/ready", tags=["health"])
def readiness(response: Response):
    worker = getattr(app.state, "editorial_worker", None)
    try:
        database._get_conn().execute("SELECT version FROM editorial_migrations LIMIT 1").fetchone()
    except Exception:
        response.status_code = 503
        return {"status": "unavailable", "database": False, "worker": False}
    worker_running = worker is not None and not worker.done()
    if not worker_running:
        response.status_code = 503
    return {"status": "ready" if worker_running else "unavailable", "database": True, "worker": worker_running}


@app.get("/docs", include_in_schema=False)
async def swagger_ui():
    return get_swagger_ui_html(
        openapi_url="/openapi.json",
        title="MediaClaw API - Swagger UI",
        swagger_favicon_url="https://fastapi.tiangolo.com/img/favicon.png",
    )


@app.get("/docs/oauth2-redirect", include_in_schema=False)
async def swagger_ui_redirect():
    return get_swagger_ui_oauth2_redirect_html()


@app.get("/scalar", include_in_schema=False)
async def scalar_playground():
    return HTMLResponse(f"""
<!DOCTYPE html>
<html lang="zh">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>MediaClaw API - Scalar Playground</title>
    <style>
        body {{ margin: 0; padding: 0; background: #0f1119; }}
    </style>
</head>
<body>
    <script
        id="api-reference"
        data-url="/openapi.json"
        data-proxy-url="https://proxy.scalar.com">
    </script>
    <script src="https://cdn.jsdelivr.net/npm/@scalar/api-reference"></script>
</body>
</html>
    """)
