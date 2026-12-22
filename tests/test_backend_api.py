import time

from fastapi.testclient import TestClient

from backend.app import create_app


class FakeSession:
    id = "sim-test"

    def __init__(self):
        self.calls = []

    def snapshot(self):
        return {"session_id": self.id, "scenario_id": "demo", "latest_seq": len(self.calls)}

    def step(self, body=None):
        self.calls.append("step")
        return {"handler": "step", "body": body}

    def transition(self, body):
        self.calls.append(body["action"])
        return {"handler": "transition", **body}

    def frame(self, full=False):
        return {
            "event_type": "fire.state_updated",
            "seq": len(self.calls),
            "payload": {"update_mode": "full" if full else "delta"},
        }

    def state(self):
        return {"step_index": len(self.calls)}

    def history(self, include_deltas=True):
        return {"points": [{"step_index": 0}, {"step_index": 1}], "total_steps": 2}

    def compare(self):
        return {"scenario_id": "demo"}

    def inventory(self):
        return {"agents": []}

    def layers(self):
        return {}

    def checkpoint(self):
        return {"checkpoint_id": "checkpoint-test"}

    def restore(self, body):
        return {"restored": body["checkpoint_id"]}

    def discard(self, body):
        return {"discarded": body["checkpoint_id"]}

    def intervene(self, body):
        return {"action_type": body["action_type"]}

    def update_resources(self, body):
        return body

    def outage(self, body):
        return body

    def contain(self):
        return {"scenario_id": "demo", "agents": []}


class FakePipeline:
    def __init__(self, archive):
        self.registered = []

    def register(self, environment):
        self.registered.append(environment)

    def close(self):
        pass

    def health(self):
        return {"status": "ok", "contract_version": "1.1.0"}

    def capabilities(self):
        return {"api_prefix": "/api/v1"}

    def scenarios(self):
        return [{"scenario_id": "demo"}]

    def environment(self, scenario_id):
        return {"scenario_id": scenario_id}

    def summary(self, scenario_id):
        if scenario_id == "domain-error":
            error = RuntimeError("scenario rejected")
            error.status = 422
            error.body = {
                "error": {"code": "INVALID_INPUT", "message": "Bad scenario", "field": "scenario_id"},
                "request_id": "from-pipeline",
                "timestamp_utc": "2026-01-01T00:00:00Z",
                "contract_version": "1.1.0",
            }
            raise error
        return {"scenario_id": scenario_id}

    def simulation(self, body):
        return FakeSession()

    def optimize(self, body):
        return {"scenario_id": body["scenario_id"], "plan_id": "plan-test"}


def make_client(tmp_path, token=None):
    app = create_app(
        pipeline_factory=FakePipeline,
        inputs_dir=tmp_path,
        api_token=token,
    )
    return TestClient(app)


def test_health_and_request_id(tmp_path):
    with make_client(tmp_path) as client:
        response = client.get("/api/v1/health", headers={"X-Request-ID": "req-test-1"})
    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == "req-test-1"
    assert response.json()["status"] == "ok"


def test_pipeline_error_status_and_request_id_are_preserved(tmp_path):
    with make_client(tmp_path) as client:
        response = client.get(
            "/api/v1/scenarios/domain-error", headers={"X-Request-ID": "caller-request-7"}
        )
    assert response.status_code == 422
    assert response.headers["X-Request-ID"] == "caller-request-7"
    assert response.json()["error"]["code"] == "INVALID_INPUT"
    assert response.json()["request_id"] == "caller-request-7"


def test_bearer_auth_and_simulation_routes(tmp_path):
    with make_client(tmp_path, token="test-secret") as client:
        assert client.get("/api/v1/scenarios").status_code == 401
        headers = {"Authorization": "Bearer test-secret"}
        created = client.post("/api/v1/simulations", json={"scenario_id": "demo"}, headers=headers)
        assert created.status_code == 201
        session_id = created.json()["session_id"]
        step = client.post(
            f"/api/v1/simulations/{session_id}/step", json={"steps": 2}, headers=headers
        )
        assert step.status_code == 200
        assert step.json() == {"handler": "step", "body": {"steps": 2}}
        transition = client.post(
            f"/api/v1/simulations/{session_id}/start",
            json={"action": "start"},
            headers=headers,
        )
        assert transition.json() == {"handler": "transition", "action": "start"}
        mismatch = client.post(
            f"/api/v1/simulations/{session_id}/pause",
            json={"action": "resume"},
            headers=headers,
        )
        assert mismatch.status_code == 422
        assert client.get(f"/api/v1/simulations/{session_id}").status_code == 401


def test_websocket_snapshot_and_heartbeat(tmp_path):
    with make_client(tmp_path) as client:
        created = client.post("/api/v1/simulations", json={"scenario_id": "demo"}).json()
        with client.websocket_connect(f"/api/v1/ws/simulations/{created['session_id']}") as socket:
            first = socket.receive_json()
            assert first["event_type"] == "fire.state_updated"
            assert first["payload"]["update_mode"] == "full"
            socket.send_json({"type": "ping"})
            assert socket.receive_json()["event_type"] == "heartbeat"


def test_async_optimize_job_is_owner_scoped(tmp_path):
    with make_client(tmp_path, token="test-secret") as client:
        headers = {"Authorization": "Bearer test-secret"}
        response = client.post(
            "/api/v1/contain/optimize?async_job=true",
            json={"scenario_id": "demo"},
            headers=headers,
        )
        assert response.status_code == 202
        job_id = response.json()["job_id"]
        for _ in range(50):
            status = client.get(f"/api/v1/jobs/{job_id}", headers=headers)
            if status.json()["status"] == "succeeded":
                break
            time.sleep(0.01)
        assert status.json()["status"] == "succeeded"
        assert status.json()["result"]["plan_id"] == "plan-test"


def test_mock_forecast_uses_server_fixture(tmp_path):
    with make_client(tmp_path) as client:
        response = client.get(
            "/api/v1/react/forecasts/firefighting_intervention?source=mock"
        )
    assert response.status_code == 200
    assert response.json()["data_origin"] == "provisional_synthetic"