# MediaClaw

MediaClaw 是面向药企院外新媒体的运营工作台。内容团队可以创建选题和版本、执行规则预审、发起人工审批、排期、导出已审稿件，并登记渠道回执和表现数据。平台还提供患者互动、医生触达、药房运营、竞品监控、归因分析和 AI 助手等业务入口。

## 本地运行

使用 Python 3.12 和 Node.js 22.12 或更高版本。以下命令从仓库根目录开始执行。

**后端**

```bash
cd backend
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python create_editorial_admin.py admin --name 平台管理员
python -m uvicorn main:app --host 127.0.0.1 --port 8000
```

管理员创建命令会应用数据库迁移，并交互提示设置密码。已有数据库先备份关系库和向量库，再启动新版本。后端启动与管理员创建命令应使用相同的运行目录和配置。[备份与试点启用步骤](docs/内容试点启用与验收.md)

**前端**

从仓库根目录另开终端。

```bash
cd frontend
npm ci
npm run dev
```

进入 [MediaClaw 本地工作台](http://localhost:5173/)。登录后，在「管理后台」保存试点渠道并创建运营、审核和发布账号。Vite 开发服务器会把 `/api` 请求代理到本机 FastAPI。

## 配置

后端读取运行目录下的 `.env` 和进程环境变量。默认配置可跑通人工编辑、审批和发布登记。AI 草稿生成另需配置模型供应方。

| 配置项 | 用途 |
| --- | --- |
| `BASE_URL`、`API_KEY`、`MODEL` | 配置生成模型。正式环境从部署配置注入密钥 |
| `DB_PATH` | 关系库路径，默认 `./data/mediaclaw.db` |
| `VEC_DB_PATH` | 向量库路径，默认 `./data/mediaclaw_vec.db` |
| `CORS_ORIGINS` | 需要跨源访问时，填写明确的前端来源列表 |

试点后端使用单进程运行。同源 HTTPS 部署、反向代理和备份恢复见 [设计文档](DESIGN.md) 和 [试点启用与验收](docs/内容试点启用与验收.md)。

## 开发检查

从 `frontend/` 运行前端检查与构建。

```bash
npm run lint -- --max-warnings=0
npm run build
```

从 `backend/` 的 Python 环境运行回归测试。

```bash
python -m unittest discover -s tests -v
```

后端测试使用临时 SQLite 与合成样本，覆盖内容创建、审批、发布、复盘和生成任务。启动后可查阅 [Swagger UI](http://127.0.0.1:8000/docs) 或 [OpenAPI JSON](http://127.0.0.1:8000/openapi.json)。
