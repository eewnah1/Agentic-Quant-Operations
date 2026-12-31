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


def test_zyrelyx_dashboard_served():
    client = TestClient(app)
    response = client.get("/zyrelyx/")
    assert response.status_code == 200
    assert "Autonomous Operations Mesh" in response.text


def test_zyrelyx_extracts_objective_shock():
    client = TestClient(app)
    response = client.post("/api/zyrelyx/run", json={"objective": "Analyze SPY and QQQ under an 8 percent market shock", "days": 80})
    assert response.status_code == 200
    data = response.json()
    risk = next(a for a in data["agents"] if a["agent"] == "RiskOfficer")
    assert risk["output"]["shock_assumption"] == -0.08


def test_zyrelyx_alias_symbols_and_selftest():
    client = TestClient(app)
    response = client.post("/api/zyrelyx/run", json={"objective": "Analyze Apple and Nvidia for a risk-controlled allocation", "days": 80})
    assert response.status_code == 200
    planner = next(a for a in response.json()["agents"] if a["agent"] == "Planner")
    assert set(planner["output"]["symbols"]) == {"AAPL", "NVDA"}

    conformance = client.get("/api/zyrelyx/selftest")
    assert conformance.status_code == 200
    data = conformance.json()
    assert data["ok"] is True
    assert all(row["ok"] for row in data["checks"])
