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
uvicorn main:app --reload --port 8081
```

内置 AI CAD 联调页：`http://127.0.0.1:8081/api/ai-cad-studio`

### 前端

```bash
cd frontend
npm install
npm run dev
```

将前端开发代理中的 API 基地址指向后端（例如 `http://127.0.0.1:8081`），与现有 `cautod_fastapi` 路由对齐即可。

## 与独立仓库的关系

- 后端演进可在本仓库 `cautod_fastapi/` 内提交；若仍需单独维护 [cautod_fastapi](https://github.com/xmustu/cautod_fastapi)，可用 `git subtree` 或定期同步。
- 前端上游为 [CAutoD_SoftWare_Front_End](https://github.com/xmustu/CAutoD_SoftWare_Front_End)，合并上游更新时可对比 `frontend/` 目录后 cherry-pick 或手动同步。
