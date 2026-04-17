# CAutoD FastAPI 服务

`cautod_fastapi` 是 CAutoD 的后端服务，提供用户认证、会话/任务管理、几何建模与 AI CAD 工作流能力。

当前分支已集成：

- LangChain RAG + Agent CAD 流程
- Qwen（OpenAI 兼容）模型接入
- CadQuery 知识库同步与向量索引
- SolidWorks（Windows/COM）工具路由
- AI CAD 异步任务提交 + 状态查询 + 文件下载
- 前端联调页面（`/api/ai-cad-studio`）

## 目录结构

- `main.py`：FastAPI 应用入口
- `apps/routes/ai_cad.py`：AI CAD 路由（生成、异步状态、知识库同步、文件下载）
- `apps/ai_cad_workflow.py`：RAG + Agent 核心流程
- `apps/routes/`：其它业务路由（user/tasks/chat/geometry/optimize）
- `database/`：Tortoise ORM 模型与数据库配置
- `core/`：鉴权、中间件、权限等核心模块
- `templates/ai_cad_studio.html`：AI CAD 前端联调页
- `test/`：pytest 用例

## 环境准备

```bash
git clone https://github.com/xmustu/cautod_fastapi.git
cd cautod_fastapi
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt
```

## 配置说明

默认读取 `.env.dev`，核心变量如下：

- 基础服务：
  - `SQLMODE` / `REDIS_HOST` / `REDIS_PORT` / `STATIC_DIR` / `STATIC_URL`
- Qwen：
  - `QWEN_API_KEY`
  - `QWEN_BASE_URL`（OpenAI 兼容地址）
  - `QWEN_MODEL`（默认 `qwen-plus`）
- 知识库路径：
  - `CADQUERY_REPO_PATH`（默认 `files/knowledge/cadquery_repo`）
  - `CADQUERY_INDEX_PATH`（默认 `files/knowledge/cadquery_index`）

## 启动服务

```bash
uvicorn main:app --reload --port 8081
```

## AI CAD 接口

### 1) 同步 cadquery 知识库

`POST /api/ai-cad/knowledge/sync`

```json
{
  "repo_url": "https://github.com/CadQuery/cadquery.git"
}
```

### 2) 同步生成（直接返回结果）

`POST /api/ai-cad/generate`

```json
{
  "prompt": "生成一个长度120宽60高30，中间孔半径10的支架",
  "preferred_tool": "auto"
}
```

`preferred_tool` 可选值：

- `auto`
- `cadquery`
- `solidworks`

### 3) 异步生成（推荐前端使用）

- 提交任务：`POST /api/ai-cad/generate/async`
- 查询状态：`GET /api/ai-cad/generate/status/{job_id}`

### 4) 下载结果文件

`GET /api/ai-cad/files/{session_id}/{file_name}`

## 前端怎么用

### 方式 A：先用内置联调页面（最快）

访问：`http://127.0.0.1:8081/api/ai-cad-studio`

页面支持：

- 输入自然语言建模需求
- 选择工具路由（auto/cadquery/solidworks）
- 触发异步任务并轮询状态
- 查看摘要、工具轨迹、检索结果
- 对生成文件进行“预览/下载”

### 方式 B：接入你自己的前端

最小调用流程：

1. 调 `POST /api/ai-cad/generate/async` 获取 `job_id`
2. 轮询 `GET /api/ai-cad/generate/status/{job_id}`
3. 状态为 `done` 后，从 `result.output_files` 提取文件名
4. 用 `session_id + file_name` 调 `GET /api/ai-cad/files/{session_id}/{file_name}`

## 测试

```bash
python -m pytest -q test/test_ai_cad_workflow.py test/test_ai_cad_api.py
```

## 注意事项

- SolidWorks 路由在 Linux/WSL 环境会自动降级；真实 COM 调用请在 Windows + SolidWorks 环境验证。
- 若未配置 Qwen，Agent 将使用演示模型兜底，流程仍可跑通。

