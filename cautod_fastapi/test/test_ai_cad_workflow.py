from pathlib import Path

from apps.ai_cad_workflow import AICADWorkflow


def test_ai_cad_workflow_generates_artifacts(tmp_path: Path):
    workflow = AICADWorkflow(base_output_dir=tmp_path)
    result = workflow.run("生成一个长度100宽60高30，中间打孔半径8的零件", "unit-test-session")

    assert result["request"]
    assert "output_files" in result
    assert Path(result["output_files"]["script"]).exists()
    assert Path(result["output_files"]["step"]).exists()
    assert Path(result["output_files"]["stl"]).exists()
    assert isinstance(result["retrieved_knowledge"], list)
    assert len(result["tool_trace"]) >= 1
