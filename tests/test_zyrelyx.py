from fastapi.testclient import TestClient

from api import app


def test_zyrelyx_mesh_end_to_end():
    client = TestClient(app)
    response = client.post("/api/zyrelyx/run", json={"objective": "Analyze SPY QQQ NVDA with risk controls", "days": 90})
    assert response.status_code == 200
    data = response.json()
    assert data["run_id"]
    assert data["orchestration"]["concurrency"]["specialist_wall_ms"] >= 0
    assert [a["agent"] for a in data["agents"]] == [
        "Planner",
        "DataConnector",
        "MarketAnalyst",
        "Backtester",
        "RiskOfficer",
        "StressExplorer",
        "ReliabilityCritic",
        "ReportWriter",
        "EvidenceLedger",
    ]
    assert all(a["status"] in {"completed", "degraded"} for a in data["agents"])
    assert data["final"]["memo"]
    assert data["final"]["actions"]
    assert len(data["final"]["audit_hash"]) == 64
    stress = next(a for a in data["agents"] if a["agent"] == "StressExplorer")["output"]
    assert set(stress["scenarios"]) == {"3%", "5%", "8%", "12%"}

    listed = client.get("/api/zyrelyx/runs")
    assert listed.status_code == 200
    assert listed.json()[0]["run_id"] == data["run_id"]

    detail = client.get(f"/api/zyrelyx/runs/{data['run_id']}")
    assert detail.status_code == 200
    assert detail.json()["run_id"] == data["run_id"]

    verification = client.get(f"/api/zyrelyx/runs/{data['run_id']}/verify")
    assert verification.status_code == 200
    assert verification.json()["ok"] is True
    assert verification.json()["expected_hash"] == data["final"]["audit_hash"]

    metrics = client.get("/api/zyrelyx/metrics")
    assert metrics.status_code == 200
    assert metrics.json()["runs_completed"] >= 1
    assert metrics.json()["memory"]["durable_rows"] >= 1

    from aqo_core.zyrelyx import RUN_REGISTRY

    RUN_REGISTRY.pop(data["run_id"], None)
    persisted = client.get(f"/api/zyrelyx/runs/{data['run_id']}")
    assert persisted.status_code == 200
    assert persisted.json()["final"]["audit_hash"] == data["final"]["audit_hash"]


def test_zyrelyx_dashboard_served():
    client = TestClient(app)
    response = client.get("/zyrelyx/")
    assert response.status_code == 200
    assert "Autonomous Operations Mesh" in response.text
    assert client.get("/api/zyrelyx/runs/not-found").status_code == 404
    assert client.get("/api/zyrelyx/runs/not-found/verify").status_code == 404
    manifest = client.get("/api/zyrelyx/manifest")
    assert manifest.status_code == 200
    assert len(manifest.json()["agents"]) == 9
    assert manifest.json()["verification"]["audit_verify"] == "/api/zyrelyx/runs/{run_id}/verify"


def test_zyrelyx_extracts_objective_shock():
    client = TestClient(app)
    response = client.post("/api/zyrelyx/run", json={"objective": "Analyze SPY and QQQ under an 8 percent market shock", "days": 80})
    assert response.status_code == 200
    data = response.json()
    risk = next(a for a in data["agents"] if a["agent"] == "RiskOfficer")
    assert risk["output"]["shock_assumption"] == -0.08


def test_zyrelyx_weighted_portfolio_cash_and_mitigations():
    client = TestClient(app)
    objective = "Analyze 35 percent SPY, 25 percent QQQ, 20 percent NVDA, 10 percent GLD and 10 percent cash. Include a five percent market shock."
    response = client.post("/api/zyrelyx/run", json={"objective": objective, "days": 90})
    assert response.status_code == 200
    data = response.json()
    risk = next(a for a in data["agents"] if a["agent"] == "RiskOfficer")["output"]
    assert risk["effective_weights"]["CASH"] == 0.1
    assert "CASH" not in next(a for a in data["agents"] if a["agent"] == "DataConnector")["output"]["sources"]
    stress = next(a for a in data["agents"] if a["agent"] == "StressExplorer")["output"]
    assert stress["recommended_mitigation"]["impact_reduction_vs_current"] >= 0


def test_zyrelyx_rate_limit_response():
    import time

    from api import ZYRELYX_RATE_BUCKETS

    client = TestClient(app)
    ZYRELYX_RATE_BUCKETS["testclient"] = [time.time()] * 12
    try:
        response = client.post("/api/zyrelyx/run", json={"objective": "Analyze SPY", "days": 60})
        assert response.status_code == 429
        assert response.json()["error"] == "rate-limited"
    finally:
        ZYRELYX_RATE_BUCKETS.pop("testclient", None)


def test_zyrelyx_alias_symbols_and_selftest():
    client = TestClient(app)
    response = client.post("/api/zyrelyx/run", json={"objective": "Analyze Apple and Nvidia for a risk-controlled allocation", "days": 80})
    assert response.status_code == 200
    planner = next(a for a in response.json()["agents"] if a["agent"] == "Planner")
    assert set(planner["output"]["symbols"]) == {"AAPL", "NVDA"}

    conformance = client.get("/api/zyrelyx/selftest")
    assert conformance.status_code == 200
    data = conformance.json()
    assert data["ok"] is True, data["checks"]
    assert all(row["ok"] for row in data["checks"])
