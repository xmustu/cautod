# CAutoD 全栈仓库

本仓库聚合 **后端** 与 **前端**，用于 AI + CAD/EDA 设计平台的一体化开发与部署。

## 目录说明

| 目录 | 说明 |
|------|------|
| `cautod_fastapi/` | 后端（FastAPI）。含 LangChain RAG + Agent、Qwen、CadQuery 知识库、SolidWorks 工具路由、AI CAD 异步任务等。详见该目录下 [README.md](cautod_fastapi/README.md)。 |
| `frontend/` | 前端基础工程，来源于 [CAutoD_SoftWare_Front_End](https://github.com/xmustu/CAutoD_SoftWare_Front_End)。在保留其技术栈与结构的前提下，与本后端 API 联调。 |

## 快速开始

### 后端

```bash
cd cautod_fastapi
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
# 按需配置 .env.dev（数据库、Redis、QWEN_* 等）
uvicorn main:app --reload --port 8000
```

与前端联调约定后端端口为 **8000**（与 `frontend/vite.config.js` 默认代理一致）。

内置 AI CAD 联调页：`http://127.0.0.1:8000/api/ai-cad-studio`

### 前端

```bash
cd frontend
cp .env.development.example .env.development
npm install
npm run dev
```

开发时 axios 使用 `VITE_API_URL=/api`，由 Vite 将 `/api`、`/files` 代理到 `VITE_PROXY_TARGET`（默认 `http://127.0.0.1:8000`）。若后端端口不同，改 `.env.development` 中的 `VITE_PROXY_TARGET` 即可。

## 与独立仓库的关系

- 后端演进可在本仓库 `cautod_fastapi/` 内提交；若仍需单独维护 [cautod_fastapi](https://github.com/xmustu/cautod_fastapi)，可用 `git subtree` 或定期同步。
- 前端上游为 [CAutoD_SoftWare_Front_End](https://github.com/xmustu/CAutoD_SoftWare_Front_End)，合并上游更新时可对比 `frontend/` 目录后 cherry-pick 或手动同步。
