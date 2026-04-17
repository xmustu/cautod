import time


def test_ai_cad_generate_async_status_and_file(app_client, monkeypatch, tmp_path):
    from apps.routes import ai_cad as ai_cad_route

    def fake_run(prompt: str, session_id: str, preferred_tool: str = "auto"):
        out_dir = tmp_path / session_id
        out_dir.mkdir(parents=True, exist_ok=True)
        script = out_dir / "model_script.py"
        step = out_dir / "model.step"
        stl = out_dir / "model.stl"
        script.write_text("print('ok')", encoding="utf-8")
        step.write_text("step", encoding="utf-8")
        stl.write_text("stl", encoding="utf-8")
        return {
            "session_id": session_id,
            "request": prompt,
            "summary": "done",
            "generated_code": "print('ok')",
            "output_files": {"script": str(script), "step": str(step), "stl": str(stl)},
            "retrieved_knowledge": [{"source": "t", "content": "c"}],
            "tool_trace": [{"tool": preferred_tool, "result": {"returncode": 0}}],
        }

    monkeypatch.setattr(ai_cad_route, "default_output_dir", lambda: tmp_path)
    monkeypatch.setattr(ai_cad_route.workflow, "run", fake_run)

    submit = app_client.post(
        "/api/ai-cad/generate/async",
        json={"prompt": "test prompt", "preferred_tool": "cadquery"},
    )
    assert submit.status_code == 200
    job_id = submit.json()["job_id"]

    result = None
    for _ in range(20):
        status_resp = app_client.get(f"/api/ai-cad/generate/status/{job_id}")
        assert status_resp.status_code == 200
        data = status_resp.json()
        if data["status"] == "done":
            result = data["result"]
            break
        time.sleep(0.1)

    assert result is not None
    assert result["summary"] == "done"
    session_id = result["session_id"]

    file_resp = app_client.get(f"/api/ai-cad/files/{session_id}/model.step")
    assert file_resp.status_code == 200
