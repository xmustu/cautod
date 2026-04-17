from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class AICADGenerateRequest(BaseModel):
    prompt: str = Field(..., description="用户的自然语言建模请求")
    session_id: Optional[str] = Field(default=None, description="可选会话 ID")
    model_format: str = Field(default="step", description="目标模型格式: step/stl")
    preferred_tool: str = Field(default="auto", description="auto/cadquery/solidworks")


class RetrievedKnowledgeItem(BaseModel):
    source: str
    content: str


class AICADGenerateResponse(BaseModel):
    session_id: str
    request: str
    summary: str
    generated_code: str
    output_files: Dict[str, str]
    retrieved_knowledge: List[RetrievedKnowledgeItem]
    tool_trace: List[Dict[str, Any]]


class AICADKnowledgeSyncRequest(BaseModel):
    repo_url: str = "https://github.com/CadQuery/cadquery.git"


class AICADKnowledgeSyncResponse(BaseModel):
    repo_sync: Dict[str, Any]
    index_result: Dict[str, Any]


class AICADAsyncSubmitResponse(BaseModel):
    job_id: str
    status: str


class AICADAsyncStatusResponse(BaseModel):
    job_id: str
    status: str
    result: Optional[AICADGenerateResponse] = None
    error: Optional[str] = None
