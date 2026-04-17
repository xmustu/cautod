# AI CAD RAG + Agent 工作流说明

本文档描述 `cautod_fastapi` 中新增的 LangChain RAG + Agent 方案，用于将用户自然语言需求转换为可执行建模脚本，并产出 3D 模型文件。

## 1. 流程概览

1. 用户通过 `/api/ai-cad/generate` 提交自然语言需求。
2. 工作流在 `apps/ai_cad_workflow.py` 中执行：
   - RAG 检索：从 CAD 知识片段中检索 Top-K 语义内容。
   - Agent 编排：基于工具（知识检索、Python 执行器）生成执行总结。
   - 建模执行：构造 CadQuery 脚本并调用 Python 解释器执行。
   - 结果校验：检测 STEP/STL 文件是否生成；失败时触发兜底文件产出。
3. 返回结构化响应：
   - 生成代码
   - 检索知识片段
   - 工具执行轨迹
   - 输出文件路径

## 2. 关键模块

- `apps/routes/ai_cad.py`: 对外 API 路由（生成 + cadquery 知识库同步）。
- `apps/ai_cad_workflow.py`: RAG + Agent 核心逻辑。
- `apps/schemas/ai_cad.py`: 请求与响应模型。
- `templates/ai_cad_studio.html`: 前端演示页（`/api/ai-cad-studio`）。

## 3. 工具策略

- **Python 解释器工具（已实现）**：
  - 执行 CadQuery 脚本
  - 导出 STEP/STL
- **SolidWorks 工具（已接入路由，分环境执行）**：
  - 通过 `preferred_tool=solidworks` 触发 SolidWorks Python 桥接执行链路。
  - 在 Windows/COM 环境可替换为 `pysolidworks` 实际建模脚本。
  - 在非 Windows 环境会自动降级并触发文件兜底产出。

## 4. 运行与联调

1. 安装依赖：`pip install -r requirements.txt`
2. 启动服务：`uvicorn main:app --reload --port 8081`
3. 访问演示页：`/api/ai-cad-studio`
4. 同步知识库：`POST /api/ai-cad/knowledge/sync`
5. 直接调用生成：`POST /api/ai-cad/generate`

## 5. 后续演进建议

- 替换 `FakeEmbeddings/FakeListLLM` 为生产模型（OpenAI / 本地 vLLM）。
- 将知识库升级为可持久化向量库（如 Milvus/PGVector）。
- 接入任务调度与异步执行，支持长任务状态跟踪。
- 增加模型几何约束检查与自动评分（当前优化部分暂缓）。
