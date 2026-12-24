"""Contract, isolation, dependency, and lifecycle tests for the modularized FastAPI backend."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from backend.app import CONTRACT_VERSION, app as default_app, create_app
from backend.core.config import load_settings
from backend.core.exceptions import BackendError


class _DummySession:
    def __init__(self, sid: str):
        self.id = sid

    def snapshot(self):
        return {"session_id": self.id, "scenario_id": "demo", "latest_seq": 0}

    def frame(self, full: bool = False):
        return {"event_type": "fire.state_updated", "seq": 0, "payload": {"update_mode": "full" if full else "delta"}}

    def transition(self, body):
        return {"action": body["action"]}


class _DummyPipeline:
    def __init__(self, archive):
        self.archive = archive
        self.closed = False
        self._counter = 0

    def register(self, env):
        pass

    def close(self):
        self.closed = True

    def health(self):
        return {"status": "ok", "contract_version": CONTRACT_VERSION}

    def capabilities(self):
        return {"api_prefix": "/api/v1"}

    def scenarios(self):
        return [{"scenario_id": "demo"}]

    def simulation(self, body):
        self._counter += 1
        return _DummySession(f"sim-{self._counter}")

    def optimize(self, body):
        return {"ok": True, "scenario_id": body.get("scenario_id")}

    def forecast(self, body):
        return {"scenario_id": body.get("scenario_id"), "cached_marker": True}


def test_default_asgi_app_and_contract_version():
    assert default_app.title == "FIRELINE API"
    assert default_app.version == CONTRACT_VERSION


def test_openapi_paths_and_methods_match_pre_refactor_baseline():
    baseline_path = Path("reports/backend_modularization/openapi_before.json")
    assert baseline_path.is_file()
    before = json.loads(baseline_path.read_text(encoding="utf-8"))
    after = create_app().openapi()
    before_ops = {
        (path, method.upper())
        for path, item in before["paths"].items()
        for method in item.keys()
        if method.lower() in {"get", "post", "put", "delete", "patch"}
    }
    after_ops = {
        (path, method.upper())
        for path, item in after["paths"].items()
        for method in item.keys()
        if method.lower() in {"get", "post", "put", "delete", "patch"}
    }
    assert before_ops == after_ops


def test_load_settings_preserves_defaults_and_overrides(tmp_path, monkeypatch):
    monkeypatch.setenv("FIRELINE_MAX_SESSIONS", "12")
    monkeypatch.setenv("FIRELINE_MAX_JOBS", "24")
    monkeypatch.setenv("FIRELINE_CORS_ORIGINS", "http://example.com, http://127.0.0.1:5173")
    cfg = load_settings(inputs_dir=tmp_path, api_token="tok", max_workers=3)
    assert cfg.inputs_dir == tmp_path
    assert cfg.api_token == "tok"
    assert cfg.max_workers == 3
    assert cfg.max_sessions == 12
    assert cfg.max_jobs == 24
    assert cfg.cors_origins == ("http://example.com", "http://127.0.0.1:5173")


def test_independent_app_instances_isolate_mutable_runtime_state(tmp_path):
    app_a = create_app(pipeline_factory=_DummyPipeline, inputs_dir=tmp_path)
    app_b = create_app(pipeline_factory=_DummyPipeline, inputs_dir=tmp_path)
    with TestClient(app_a) as ca, TestClient(app_b) as cb:
        assert app_a.state.runtime is not app_b.state.runtime
        r_a = ca.post("/api/v1/simulations", json={"scenario_id": "demo"})
        assert r_a.status_code == 201
        sid_a = r_a.json()["session_id"]
        assert ca.get(f"/api/v1/simulations/{sid_a}").status_code == 200
        # App B must NOT see App A's session!
        assert cb.get(f"/api/v1/simulations/{sid_a}").status_code == 404
        # Async job isolation
        j_a = ca.post("/api/v1/contain/optimize?async_job=true", json={"scenario_id": "demo"})
        assert j_a.status_code == 202
        jid_a = j_a.json()["job_id"]
        assert cb.get(f"/api/v1/jobs/{jid_a}").status_code == 404


def test_lifespan_shutdown_clears_state_and_closes_pipeline(tmp_path):
    holder = {}

    def factory(archive):
        p = _DummyPipeline(archive)
        holder["pipeline"] = p
        return p

    app = create_app(pipeline_factory=factory, inputs_dir=tmp_path)
    with TestClient(app) as client:
        assert client.get("/api/v1/health").status_code == 200
        assert client.post("/api/v1/simulations", json={"scenario_id": "demo"}).status_code == 201
        assert len(app.state.runtime.sessions) == 1
        assert holder["pipeline"].closed is False
    # After exit, pipeline is closed and mutable session maps cleared
    assert holder["pipeline"].closed is True
    assert len(app.state.runtime.sessions) == 0
    assert len(app.state.runtime.jobs) == 0


def test_error_envelope_and_request_id_contract(tmp_path):
    app = create_app(pipeline_factory=_DummyPipeline, inputs_dir=tmp_path, api_token="secret")
    with TestClient(app) as client:
        unauth = client.get("/api/v1/scenarios", headers={"X-Request-ID": "req-auth-1"})
        assert unauth.status_code == 401
        assert unauth.headers["X-Request-ID"] == "req-auth-1"
        assert unauth.json()["error"]["code"] == "UNAUTHENTICATED"

        headers = {"Authorization": "Bearer secret", "X-Request-ID": "req-404-1"}
        missing = client.get("/api/v1/jobs/job-missing", headers=headers)
        assert missing.status_code == 404
        assert missing.json()["error"]["code"] == "NOT_FOUND"
        assert missing.json()["request_id"] == "req-404-1"
        assert missing.json()["contract_version"] == CONTRACT_VERSION

        err = BackendError(422, "INVALID_INPUT", "bad field", "x")
        assert err.status == 422
        assert err.body["error"]["field"] == "x"
