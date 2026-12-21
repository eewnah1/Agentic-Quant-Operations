from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Any

from .analytics import momentum_backtest, portfolio_snapshot, technical_snapshot
from .data import load_many
from .llm import complete, llm_status


@dataclass
class AgentStep:
    agent: str
    role: str
    output: dict[str, Any]
    confidence: float


def _verdict(snapshot: dict[str, Any]) -> tuple[str, list[str]]:
    reasons = []
    score = 0
    if snapshot.get("trend_score", 0) >= 1:
        score += 2; reasons.append("positive trend structure")
    elif snapshot.get("trend_score", 0) <= -1:
        score -= 2; reasons.append("negative trend structure")
    if snapshot.get("rsi_14", 50) > 72:
        score -= 1; reasons.append("overbought momentum")
    elif snapshot.get("rsi_14", 50) < 32:
        score += 1; reasons.append("mean-reversion setup")
    if snapshot.get("sharpe", 0) > 0.8:
        score += 1; reasons.append("attractive risk-adjusted return")
    if snapshot.get("volatility", 0) > 0.45:
        score -= 1; reasons.append("high volatility")
    if score >= 2:
        return "constructive", reasons
    if score <= -2:
        return "defensive", reasons
    return "neutral / risk-controlled", reasons or ["mixed evidence"]


def run_research_network(symbols: list[str], days: int = 180, prefer_llm: str | None = "nebius-token-factory") -> dict[str, Any]:
    symbols = [s.upper().strip() for s in symbols if s.strip()][:8] or ["SPY", "QQQ", "AAPL"]
    frames, sources = load_many(symbols, days)
    portfolio = portfolio_snapshot(frames)
    steps: list[AgentStep] = []

    market_out = {}
    for row in portfolio["assets"]:
        verdict, reasons = _verdict(row)
        market_out[row["symbol"]] = {**row, "verdict": verdict, "evidence": reasons}
    steps.append(AgentStep("MarketAnalyst", "technical and regime analysis", market_out, 0.86))

    bt = {symbol: momentum_backtest(frame) for symbol, frame in frames.items()}
    steps.append(AgentStep("Backtester", "walk-forward style momentum validation", bt, 0.78))

    risk = {
        "portfolio_risk_score": portfolio["portfolio_risk_score"],
        "correlation_clusters": portfolio["correlation"],
        "guardrails": [
            "cap single-name exposure at 20%",
            "reduce gross exposure when portfolio risk score exceeds 65",
            "require confirmation from both trend and risk-adjusted performance",
        ],
    }
    steps.append(AgentStep("RiskManager", "portfolio risk and concentration control", risk, 0.9))

    allocation = []
    total_pos = sum(max(0, v["output"].get("trend_score", 0)) for v in []) or 0
    for row in portfolio["assets"]:
        verdict = market_out[row["symbol"]]["verdict"]
        weight = 0.12 if verdict == "constructive" else 0.04 if verdict.startswith("neutral") else 0.0
        allocation.append({"symbol": row["symbol"], "target_weight": weight, "verdict": verdict})
    steps.append(AgentStep("PortfolioStrategist", "allocation synthesis", {"targets": allocation}, 0.74))

    compact = {
        "symbols": symbols,
        "market": {k: {"close": v["close"], "trend": v["trend_score"], "rsi": v["rsi_14"], "sharpe": v["sharpe"], "verdict": v["verdict"], "evidence": v["evidence"]} for k, v in market_out.items()},
        "risk": {"portfolio_risk_score": risk["portfolio_risk_score"]},
        "allocation": allocation,
    }
    system = "You are a precise institutional quantitative research copilot. Write concise, evidence-grounded output with explicit uncertainty. Never claim guaranteed returns."
    prompt = "Create an investment committee memo from this JSON evidence. Include thesis, key risks, allocation stance, and next validation steps: " + str(compact)
    llm = complete(system, prompt, prefer=prefer_llm)
    if llm.text:
        memo = llm.text
    else:
        memo = (
            "Investment committee memo: the network is "
            + ("constructive" if sum(a["target_weight"] for a in allocation) > 0.2 else "selective")
            + " on the strongest trend/risk-adjusted names while keeping exposure risk-controlled. "
            + "Evidence: "
            + "; ".join(f"{a['symbol']}={a['verdict']}" for a in allocation)
            + ". Validate with transaction costs, out-of-sample data, news catalysts, and drawdown stress tests before acting."
        )
    steps.append(AgentStep("ReportWriter", "committee-ready synthesis", {"memo": memo, "provider": llm.provider, "model": llm.model}, 0.82 if llm.text else 0.68))

    return {
        "symbols": symbols,
        "sources": sources,
        "network": "agentic-quant-operations/v1",
        "llm": llm_status(),
        "steps": [asdict(s) for s in steps],
        "summary": memo,
    }
