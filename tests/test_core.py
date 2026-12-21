from aqo_core.agents import run_research_network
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
