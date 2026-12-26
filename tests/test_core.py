from aqo_core.agents import run_nebius_copilot, run_research_network
from aqo_core.analytics import momentum_backtest, technical_snapshot
from aqo_core.data import synthetic_ohlcv


def test_research_network_shape():
    result = run_research_network(["SPY", "QQQ"], 90, prefer_llm="none")
    assert result["network"] == "agentic-quant-operations/v1"
    assert len(result["steps"]) == 5
    assert "summary" in result


def test_analytics_are_deterministic():
    frame = synthetic_ohlcv("TEST", 100, seed=7)
    snap = technical_snapshot(frame)
    bt = momentum_backtest(frame)
    assert snap["close"] > 0
    assert "sharpe" in bt


def test_nebius_copilot_v2_shape():
    result = run_nebius_copilot(["SPY", "QQQ"], {"SPY": 40, "QQQ": 30, "CASH": 30}, days=90, market_shock=-0.05, include_catalysts=False)
    assert result["network"] == "nebius-quant-copilot/v2"
    assert len(result["steps"]) == 9
    assert result["steps"][0]["agent"] == "DataSteward"
    assert result["steps"][4]["agent"] == "PortfolioRiskEngine"
    assert result["steps"][5]["output"]["portfolio_impact"] < 0
    assert result["nebius"]["base_url"].startswith("https://api.tokenfactory.nebius.com")
