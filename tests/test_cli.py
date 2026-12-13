import json

from conduit.cli import load_config, show
from conduit.trace import Tracer


def test_tracer_appends_one_line_per_event(tmp_path):
    t = Tracer(str(tmp_path / "traces"))
    t.log("llm", step=1, tool_calls=["files.read"])
    t.log("tool", name="files.read", path=tmp_path)   # non-JSON values are written as strings
    lines = [json.loads(x) for x in t.path.read_text(encoding="utf-8").splitlines()]
    assert [e["kind"] for e in lines] == ["llm", "tool"]
    assert {e["run"] for e in lines} == {t.run_id}
    assert lines[1]["path"] == str(tmp_path)
    assert t.events[1]["path"] == tmp_path   # in memory the value is kept as is


def test_tracer_without_folder_keeps_events_in_memory(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    t = Tracer(None)
    t.log("llm", step=1)
    assert t.path is None and len(t.events) == 1
    assert list(tmp_path.iterdir()) == []


def test_load_config_fills_model_from_env(tmp_path, monkeypatch):
    monkeypatch.setenv("CONDUIT_BASE_URL", "http://gpu-box:9000/v1")
    monkeypatch.setenv("CONDUIT_MODEL", "qwen")
    monkeypatch.delenv("CONDUIT_API_KEY", raising=False)
    path = tmp_path / "servers.json"
    path.write_text(json.dumps({"servers": {}, "model": {"name": "pinned"}}), encoding="utf-8")
    model = load_config(path)["model"]
    assert model == {"name": "pinned", "base_url": "http://gpu-box:9000/v1", "api_key": "local"}

    path.write_text(json.dumps({"servers": {}}), encoding="utf-8")
    assert load_config(path)["model"]["name"] == "qwen"


def test_show_prints_tool_steps_only(capsys):
    show("llm", {"step": 1, "tool_calls": [], "seconds": 0.4})
    show("llm", {"step": 2, "tool_calls": ["files.read", "db.query"], "seconds": 1.2})
    show("tool", {"name": "db.query", "args": {"sql": "select 1"}, "ok": False, "preview": "x" * 300})
    out = capsys.readouterr().out.splitlines()
    assert out[0] == "  step 2: model wants files.read, db.query (1.2s)"
    assert out[1].startswith("    db.query({'sql': 'select 1'}) -> error: 'xxx")
    assert len(out) == 2 and len(out[1]) < 200
