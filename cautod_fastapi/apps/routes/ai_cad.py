from datetime import datetime
from uuid import uuid4
from pathlib import Path
import asyncio
from typing import Any, Dict

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from apps.ai_cad_workflow import AICADWorkflow, default_output_dir
from apps.schemas.ai_cad import (
    AICADGenerateRequest,
    AICADGenerateResponse,
    AICADKnowledgeSyncRequest,
    AICADKnowledgeSyncResponse,
    AICADAsyncSubmitResponse,
    AICADAsyncStatusResponse,
)
from config import settings


router = APIRouter(prefix="/ai-cad", tags=["AI CAD"])
workflow = AICADWorkflow(
    base_output_dir=default_output_dir(),
    knowledge_index_dir=Path(settings.CADQUERY_INDEX_PATH),
)
_jobs: Dict[str, Dict[str, Any]] = {}


@router.post("/generate", response_model=AICADGenerateResponse, summary="RAG + Agent 生成 3D 模型")
async def generate_3d_model(payload: AICADGenerateRequest):
    session_id = payload.session_id or datetime.now().strftime("%Y%m%d%H%M%S") + "-" + uuid4().hex[:8]
    result = workflow.run(
        prompt=payload.prompt,
        session_id=session_id,
        preferred_tool=payload.preferred_tool,
    )
    return AICADGenerateResponse(**result)


async def _run_job(job_id: str, payload: AICADGenerateRequest, session_id: str):
    try:
        _jobs[job_id]["status"] = "running"
        result = workflow.run(
            prompt=payload.prompt,
            session_id=session_id,
            preferred_tool=payload.preferred_tool,
        )
        _jobs[job_id]["status"] = "done"
        _jobs[job_id]["result"] = AICADGenerateResponse(**result).model_dump()
    except Exception as exc:
        _jobs[job_id]["status"] = "failed"
        _jobs[job_id]["error"] = str(exc)


@router.post("/generate/async", response_model=AICADAsyncSubmitResponse, summary="异步提交 3D 模型生成任务")
async def submit_generate_job(payload: AICADGenerateRequest):
    session_id = payload.session_id or datetime.now().strftime("%Y%m%d%H%M%S") + "-" + uuid4().hex[:8]
    job_id = "job-" + uuid4().hex
    _jobs[job_id] = {"status": "queued", "session_id": session_id, "result": None, "error": None}
    asyncio.create_task(_run_job(job_id, payload, session_id))
    return AICADAsyncSubmitResponse(job_id=job_id, status="queued")


@router.get("/generate/status/{job_id}", response_model=AICADAsyncStatusResponse, summary="查询异步任务状态")
async def get_generate_job_status(job_id: str):
    job = _jobs.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="任务不存在")
    result = AICADGenerateResponse(**job["result"]) if job.get("result") else None
    return AICADAsyncStatusResponse(job_id=job_id, status=job["status"], result=result, error=job.get("error"))


@router.post("/knowledge/sync", response_model=AICADKnowledgeSyncResponse, summary="同步 cadquery 仓库并重建索引")
async def sync_cadquery_knowledge(payload: AICADKnowledgeSyncRequest):
    repo_path = Path(settings.CADQUERY_REPO_PATH)
    sync_result = workflow.sync_cadquery_repo(payload.repo_url, repo_path)
    index_result = workflow.ingest_cadquery_repo(repo_path)
    return AICADKnowledgeSyncResponse(repo_sync=sync_result, index_result=index_result)


@router.get("/files/{session_id}/{file_name}", summary="下载 AI CAD 结果文件")
async def download_ai_cad_file(session_id: str, file_name: str):
    safe_name = Path(file_name).name
    file_path = default_output_dir() / session_id / safe_name
    if not file_path.is_file():
        raise HTTPException(status_code=404, detail="文件不存在")
    return FileResponse(path=file_path, filename=safe_name)
