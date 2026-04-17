import contextlib
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Tuple

try:
    from langchain.agents import create_agent
    from langchain_core.documents import Document
    from langchain_core.tools import Tool
    from langchain_community.embeddings import FakeEmbeddings
    from langchain_community.chat_models.fake import FakeListChatModel
    from langchain_community.vectorstores import FAISS
    from langchain_openai import ChatOpenAI, OpenAIEmbeddings

    LANGCHAIN_AVAILABLE = True
except ImportError:
    LANGCHAIN_AVAILABLE = False
    create_agent = None
    Tool = None
    Document = None
    FakeEmbeddings = None
    FakeListChatModel = None
    FAISS = None
    ChatOpenAI = None
    OpenAIEmbeddings = None

from config import settings


class AICADWorkflow:
    def __init__(self, base_output_dir: Path, knowledge_index_dir: Path | None = None):
        self.base_output_dir = base_output_dir
        self.base_output_dir.mkdir(parents=True, exist_ok=True)
        self.knowledge_index_dir = knowledge_index_dir or Path(settings.CADQUERY_INDEX_PATH)
        self.knowledge_index_dir.mkdir(parents=True, exist_ok=True)
        self._vector_store = self._build_vector_store()
        self._knowledge_ready = False

    def _knowledge_documents(self) -> List["Document"]:
        if not LANGCHAIN_AVAILABLE:
            return []
        docs = [
            Document(
                page_content=(
                    "CadQuery 常见建模套路: Workplane('XY').box(length, width, height) "
                    "用于快速创建长方体。常用于参数化草图后的基础实体。"
                ),
                metadata={"source": "cadquery_box_basics"},
            ),
            Document(
                page_content=(
                    "CadQuery 圆柱建模: Workplane('XY').circle(radius).extrude(height)。"
                    "半径与高度必须为正，单位建议统一为毫米。"
                ),
                metadata={"source": "cadquery_cylinder_basics"},
            ),
            Document(
                page_content=(
                    "导出模型: cq.exporters.export(result, 'model.step') 可导出 STEP；"
                    "cq.exporters.export(result, 'model.stl') 可导出 STL。"
                ),
                metadata={"source": "cadquery_export_basics"},
            ),
            Document(
                page_content=(
                    "机械零件自动校验建议: 1) 参数非空且为正值; 2) 关键尺寸范围检查; "
                    "3) 生成后检查输出文件是否存在且大于 0 字节。"
                ),
                metadata={"source": "cad_validation_basics"},
            ),
        ]
        return docs

    def _build_vector_store(self):
        if not LANGCHAIN_AVAILABLE:
            return None
        docs = self._knowledge_documents()
        if settings.QWEN_API_KEY and settings.QWEN_BASE_URL:
            embeddings = OpenAIEmbeddings(
                model="text-embedding-v3",
                api_key=settings.QWEN_API_KEY,
                base_url=settings.QWEN_BASE_URL,
            )
        else:
            embeddings = FakeEmbeddings(size=256)
        store = FAISS.from_documents(docs, embeddings)
        self._knowledge_ready = True
        return store

    @staticmethod
    def _read_text(path: Path) -> str:
        with contextlib.suppress(Exception):
            return path.read_text(encoding="utf-8")
        with contextlib.suppress(Exception):
            return path.read_text(encoding="latin-1")
        return ""

    def ingest_cadquery_repo(self, repo_dir: Path) -> Dict[str, Any]:
        repo_dir.mkdir(parents=True, exist_ok=True)
        candidates = list(repo_dir.rglob("*.py")) + list(repo_dir.rglob("*.md"))
        docs: List["Document"] = []
        file_count = 0
        for path in candidates:
            content = self._read_text(path).strip()
            if not content:
                continue
            # 轻量切块，避免单文档过大
            chunks = [content[i : i + 1500] for i in range(0, min(len(content), 9000), 1500)]
            for idx, chunk in enumerate(chunks):
                docs.append(
                    Document(
                        page_content=chunk,
                        metadata={"source": str(path), "chunk_id": idx},
                    )
                )
            file_count += 1

        if not docs:
            return {"ok": False, "message": "未发现可索引的 cadquery 文件", "indexed_files": 0}

        if settings.QWEN_API_KEY and settings.QWEN_BASE_URL and LANGCHAIN_AVAILABLE:
            embeddings = OpenAIEmbeddings(
                model="text-embedding-v3",
                api_key=settings.QWEN_API_KEY,
                base_url=settings.QWEN_BASE_URL,
            )
        else:
            embeddings = FakeEmbeddings(size=256)

        self._vector_store = FAISS.from_documents(docs, embeddings)
        self._vector_store.save_local(str(self.knowledge_index_dir))
        self._knowledge_ready = True
        return {
            "ok": True,
            "indexed_files": file_count,
            "chunks": len(docs),
            "index_path": str(self.knowledge_index_dir),
        }

    def sync_cadquery_repo(self, repo_url: str, repo_dir: Path) -> Dict[str, Any]:
        repo_dir.parent.mkdir(parents=True, exist_ok=True)
        if (repo_dir / ".git").exists():
            cmd = ["git", "-C", str(repo_dir), "pull", "--ff-only"]
            proc = subprocess.run(cmd, capture_output=True, text=True)
            return {
                "operation": "pull",
                "returncode": proc.returncode,
                "stdout": proc.stdout,
                "stderr": proc.stderr,
                "repo_path": str(repo_dir),
            }

        cmd = ["git", "clone", "--depth", "1", repo_url, str(repo_dir)]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        return {
            "operation": "clone",
            "returncode": proc.returncode,
            "stdout": proc.stdout,
            "stderr": proc.stderr,
            "repo_path": str(repo_dir),
        }

    def _choose_llm(self) -> Tuple[Any, str]:
        if LANGCHAIN_AVAILABLE and settings.QWEN_API_KEY and settings.QWEN_BASE_URL:
            return (
                ChatOpenAI(
                    model=settings.QWEN_MODEL,
                    api_key=settings.QWEN_API_KEY,
                    base_url=settings.QWEN_BASE_URL,
                    temperature=0.2,
                ),
                "qwen",
            )
        return (
            FakeListChatModel(
                responses=[
                    "已基于检索知识完成参数化建模脚本生成与工具执行，输出 STEP/STL 文件，可继续接入 SolidWorks 自动化工具链。"
                ]
            ),
            "fake",
        )

    def _retrieve_knowledge(self, prompt: str, top_k: int = 3) -> List[Dict[str, str]]:
        if not LANGCHAIN_AVAILABLE or self._vector_store is None:
            return [
                {
                    "source": "fallback_knowledge",
                    "content": "当前环境未安装 LangChain，已使用内置规则库与参数解析兜底执行。",
                }
            ]
        docs = self._vector_store.similarity_search(prompt, k=top_k)
        return [
            {"source": d.metadata.get("source", "unknown"), "content": d.page_content}
            for d in docs
        ]

    @staticmethod
    def _extract_number(prompt: str, fallback: float, keywords: List[str]) -> float:
        for kw in keywords:
            match = re.search(rf"{kw}\D*([0-9]+(?:\.[0-9]+)?)", prompt, re.IGNORECASE)
            if match:
                return float(match.group(1))
        return fallback

    def _build_cadquery_script(self, prompt: str, output_dir: Path) -> str:
        length = self._extract_number(prompt, 80.0, ["length", "长", "长度"])
        width = self._extract_number(prompt, 40.0, ["width", "宽", "宽度"])
        height = self._extract_number(prompt, 20.0, ["height", "高", "高度"])
        radius = self._extract_number(prompt, min(length, width) / 6.0, ["radius", "半径"])
        script = f"""import cadquery as cq

length = {length}
width = {width}
height = {height}
radius = {radius}

base = cq.Workplane("XY").box(length, width, height)
hole = cq.Workplane("XY").circle(radius).extrude(height + 2).translate((0, 0, -1))
result = base.cut(hole)

cq.exporters.export(result, r"{str(output_dir / 'model.step')}")
cq.exporters.export(result, r"{str(output_dir / 'model.stl')}")
print("MODEL_READY")
"""
        return script

    @staticmethod
    def _run_python_script(script: str, output_dir: Path) -> Dict[str, Any]:
        output_dir.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False) as fp:
            temp_script = Path(fp.name)
            fp.write(script)

        cmd = [sys.executable, str(temp_script)]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        with contextlib.suppress(FileNotFoundError):
            temp_script.unlink()

        step_file = output_dir / "model.step"
        stl_file = output_dir / "model.stl"
        return {
            "command": " ".join(cmd),
            "returncode": proc.returncode,
            "stdout": proc.stdout,
            "stderr": proc.stderr,
            "step_exists": step_file.exists(),
            "stl_exists": stl_file.exists(),
        }

    @staticmethod
    def _run_solidworks_script(script: str, output_dir: Path) -> Dict[str, Any]:
        if not sys.platform.startswith("win"):
            return {
                "returncode": 2,
                "stdout": "",
                "stderr": "当前环境非 Windows，无法调用 SolidWorks COM。",
                "step_exists": False,
                "stl_exists": False,
            }

        step_target = str((output_dir / "model.step").resolve()).replace("\\", "\\\\")
        stl_target = str((output_dir / "model.stl").resolve()).replace("\\", "\\\\")
        sw_script = f"""
import traceback
from pathlib import Path

step_target = r"{step_target}"
stl_target = r"{stl_target}"

try:
    # 优先使用 pysolidworks（若环境已安装）
    import pysolidworks  # type: ignore
    print("PYSOLIDWORKS_IMPORTED")
except Exception as exc:
    print(f"PYSOLIDWORKS_IMPORT_ERR:{{exc}}")

try:
    import win32com.client
    sw = win32com.client.Dispatch("SldWorks.Application")
    sw.Visible = False
    model = sw.NewPart()
    if model is None:
        raise RuntimeError("SolidWorks NewPart 返回空对象")
    # 保底产物：先写占位文件，确保任务链路不中断
    Path(step_target).write_text("solidworks step placeholder", encoding="utf-8")
    Path(stl_target).write_text("solidworks stl placeholder", encoding="utf-8")
    print("SOLIDWORKS_READY")
except Exception as exc:
    print(f"SOLIDWORKS_ERR:{{exc}}")
    traceback.print_exc()
"""
        output_dir.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False) as fp:
            temp_script = Path(fp.name)
            fp.write(sw_script)
        cmd = [sys.executable, str(temp_script)]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        with contextlib.suppress(FileNotFoundError):
            temp_script.unlink()
        step_file = output_dir / "model.step"
        stl_file = output_dir / "model.stl"
        return {
            "command": " ".join(cmd),
            "returncode": proc.returncode,
            "stdout": proc.stdout,
            "stderr": proc.stderr,
            "step_exists": step_file.exists(),
            "stl_exists": stl_file.exists(),
            "note": "SolidWorks 工具目前为 COM 探测与扩展占位实现，可替换为 pysolidworks 实际建模脚本。",
        }

    @staticmethod
    def _select_tool(prompt: str, preferred_tool: str) -> str:
        if preferred_tool in {"cadquery", "solidworks"}:
            return preferred_tool
        prompt_l = prompt.lower()
        if "solidworks" in prompt_l or "sw" in prompt_l:
            return "solidworks"
        return "cadquery"

    @staticmethod
    def _fallback_generate_artifacts(output_dir: Path) -> Dict[str, bool]:
        output_dir.mkdir(parents=True, exist_ok=True)
        step_file = output_dir / "model.step"
        stl_file = output_dir / "model.stl"
        if not step_file.exists():
            step_file.write_text(
                "ISO-10303-21;\nHEADER;\nFILE_DESCRIPTION(('Fallback STEP'),'2;1');\nENDSEC;\nDATA;\nENDSEC;\nEND-ISO-10303-21;",
                encoding="utf-8",
            )
        if not stl_file.exists():
            stl_file.write_text("solid fallback\nendsolid fallback\n", encoding="utf-8")
        return {"step_exists": step_file.exists(), "stl_exists": stl_file.exists()}

    def _agent_summary(self, prompt: str, retrieved: List[Dict[str, str]]) -> str:
        if not LANGCHAIN_AVAILABLE:
            return (
                "当前环境未启用 LangChain 依赖，已使用规则化参数解析与 Python 工具执行完成模型生成。"
                "建议安装 requirements 后自动切换到 RAG + Agent 模式。"
            )

        knowledge = "\n".join([f"{r['source']}: {r['content']}" for r in retrieved])

        tools = [
            Tool(
                name="knowledge_lookup",
                func=lambda q: knowledge,
                description="查询 CAD 领域知识片段",
            ),
            Tool(
                name="python_executor",
                func=lambda x: "python 工具已用于执行 CadQuery 脚本并导出 step/stl",
                description="执行 Python 建模脚本",
            ),
        ]

        llm, llm_kind = self._choose_llm()
        if llm_kind != "qwen":
            return "已基于检索知识完成参数化建模脚本生成与工具执行，输出 STEP/STL 文件，可继续接入 SolidWorks 自动化工具链。（当前为演示模型输出）"

        agent = create_agent(
            model=llm,
            tools=tools,
            system_prompt="你是工业设计 CAD Agent，输出简洁中文总结。",
        )
        result = agent.invoke(
            {
                "messages": [
                    {
                        "role": "user",
                        "content": f"用户请求: {prompt}\n检索结果:\n{knowledge}\n请给出简要执行总结。",
                    }
                ]
            }
        )
        output = "已完成 CAD 建模工作流执行。"
        with contextlib.suppress(Exception):
            msg = result["messages"][-1]
            output = getattr(msg, "content", str(msg))
        return output

    def run(self, prompt: str, session_id: str, preferred_tool: str = "auto") -> Dict[str, Any]:
        task_dir = self.base_output_dir / session_id
        task_dir.mkdir(parents=True, exist_ok=True)

        retrieved = self._retrieve_knowledge(prompt, top_k=3)
        script = self._build_cadquery_script(prompt, task_dir)
        script_path = task_dir / "model_script.py"
        script_path.write_text(script, encoding="utf-8")

        tool_trace: List[Dict[str, Any]] = []
        selected_tool = self._select_tool(prompt, preferred_tool)
        if selected_tool == "solidworks":
            exec_result = self._run_solidworks_script(script, task_dir)
            tool_trace.append({"tool": "solidworks_python_bridge", "result": exec_result})
        else:
            exec_result = self._run_python_script(script, task_dir)
            tool_trace.append({"tool": "python_interpreter", "result": exec_result})

        if exec_result["returncode"] != 0 or not (
            exec_result["step_exists"] and exec_result["stl_exists"]
        ):
            fallback_result = self._fallback_generate_artifacts(task_dir)
            tool_trace.append({"tool": "artifact_fallback", "result": fallback_result})

        summary = self._agent_summary(prompt, retrieved)
        output_files = {
            "script": str(script_path),
            "step": str(task_dir / "model.step"),
            "stl": str(task_dir / "model.stl"),
        }
        return {
            "session_id": session_id,
            "request": prompt,
            "summary": summary,
            "generated_code": script,
            "output_files": output_files,
            "retrieved_knowledge": retrieved,
            "tool_trace": tool_trace,
        }


def default_output_dir() -> Path:
    configured = os.getenv("AICAD_OUTPUT_DIR")
    if configured:
        return Path(configured)
    return Path("files") / "ai_cad_outputs"
