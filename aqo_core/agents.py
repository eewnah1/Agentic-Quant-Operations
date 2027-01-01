from __future__ import annotations

import json
import os
from dataclasses import dataclass, asdict
from typing import Any

from .analytics import (
    momentum_backtest,
    portfolio_snapshot,
    stress_test_portfolio,
    technical_snapshot,
    weighted_portfolio_snapshot,
)
from .data import load_many
from .llm import complete, complete_named_provider, llm_status
from .news import tavily_catalysts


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


def _market_outputs(portfolio: dict[str, Any]) -> dict[str, Any]:
    market_out = {}
    for row in portfolio["assets"]:
        verdict, reasons = _verdict(row)
        market_out[row["symbol"]] = {**row, "verdict": verdict, "evidence": reasons}
    return market_out


def _allocation_candidates(market_out: dict[str, Any], backtests: dict[str, Any]) -> list[dict[str, Any]]:
    scored = []
    for symbol, row in market_out.items():
        bt = backtests.get(symbol, {}).get("best", {})
        score = max(0.0, float(row.get("trend_score", 0))) * 1.2
        score += max(0.0, float(row.get("sharpe", 0))) * 1.4
        score += max(0.0, float(bt.get("sharpe", 0))) * 0.7
        score -= max(0.0, float(row.get("volatility", 0)) - 0.30) * 3.0
        if row.get("verdict") == "defensive":
            score = 0.0
        scored.append({"symbol": symbol, "score": round(max(0.0, score), 4), "verdict": row.get("verdict")})
    total = sum(item["score"] for item in scored)
    allocation = []
    invested = 0.0
    for item in scored:
        raw = item["score"] / total if total else 0.0
        weight = min(0.20, raw * 0.72) if raw else 0.0
        invested += weight
        allocation.append({**item, "target_weight": round(weight, 4), "risk_cap": 0.20})
    cash = max(0.0, 1.0 - invested)
    return allocation + [{"symbol": "CASH", "score": 0, "verdict": "residual reserve", "target_weight": round(cash, 4), "risk_cap": 1.0}]


def run_research_network(symbols: list[str], days: int = 180, prefer_llm: str | None = "nebius-token-factory") -> dict[str, Any]:
    symbols = [s.upper().strip() for s in symbols if s.strip()][:8] or ["SPY", "QQQ", "AAPL"]
    frames, sources = load_many(symbols, days)
    portfolio = portfolio_snapshot(frames)
    steps: list[AgentStep] = []

    market_out = _market_outputs(portfolio)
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


def _parse_weights(raw: dict[str, float] | None, symbols: list[str]) -> dict[str, float]:
    if raw:
        return {str(k).upper().strip(): float(v) for k, v in raw.items() if str(k).strip() and float(v) >= 0}
    count = max(1, len(symbols))
    risky = 0.8 / count
    weights = {symbol: round(risky * 100, 2) for symbol in symbols}
    weights["CASH"] = 20.0
    return weights


def _backtest_grid(frames: dict[str, Any]) -> dict[str, Any]:
    output: dict[str, Any] = {}
    for symbol, frame in frames.items():
        variants = []
        for fast, slow in ((5, 20), (10, 40), (20, 80)):
            result = momentum_backtest(frame, fast=fast, slow=slow)
            if "error" not in result:
                cost_drag = round(result.get("trades", 0) * 0.0005 / max(1, len(frame)), 5)
                variants.append({**result, "estimated_cost_drag": cost_drag, "net_sharpe": round(result.get("sharpe", 0) - cost_drag * 10, 3)})
        best = max(variants, key=lambda row: row.get("net_sharpe", -999), default={})
        benchmark = momentum_backtest(frame)
        output[symbol] = {
            "best": best,
            "baseline": benchmark,
            "variants": [{k: row.get(k) for k in ("fast", "slow", "sharpe", "net_sharpe", "total_return", "benchmark_return", "max_drawdown", "trades", "exposure")} for row in variants],
        }
    return output


def _json_object(text: str | None) -> dict[str, Any]:
    if not text:
        return {}
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end <= start:
        return {}
    try:
        value = json.loads(text[start : end + 1])
        return value if isinstance(value, dict) else {}
    except Exception:
        return {}


def run_nebius_copilot(
    symbols: list[str],
    weights: dict[str, float] | None = None,
    days: int = 180,
    market_shock: float = -0.05,
    include_catalysts: bool = True,
) -> dict[str, Any]:
    """Run the differentiated Nebius research copilot.

    Quantitative evidence stays deterministic and auditable. Nebius Token Factory is
    called directly for the final memo/critique only when NEBIUS_API_KEY is configured;
    no third-party router is used.
    """
    symbols = [s.upper().strip() for s in symbols if s.strip()][:8] or ["SPY", "QQQ", "NVDA"]
    weights = _parse_weights(weights, symbols)
    market_shock = max(-0.30, min(0.10, float(market_shock)))
    frames, sources = load_many(symbols, days)
    steps: list[AgentStep] = []

    observations = {symbol: int(len(frame)) for symbol, frame in frames.items()}
    steps.append(AgentStep("DataSteward", "source validation, caching and reproducibility", {"sources": sources, "observations": observations, "symbols": symbols}, 0.95))

    catalysts = tavily_catalysts(symbols) if include_catalysts else {"configured": False, "provider": "disabled-for-test", "items": []}
    steps.append(AgentStep("CatalystResearcher", "current public news and event context through Tavily when configured", catalysts, 0.78 if catalysts.get("items") else 0.58))

    portfolio = portfolio_snapshot(frames)
    market = _market_outputs(portfolio)
    steps.append(AgentStep("MarketAnalyst", "technical and regime analysis", market, 0.86))

    backtests = _backtest_grid(frames)
    steps.append(AgentStep("Backtester", "parameter-swept momentum validation with cost sensitivity", backtests, 0.80))

    weighted = weighted_portfolio_snapshot(frames, weights)
    correlations = portfolio.get("correlation", {})
    risk_output = {**weighted, "correlation_clusters": correlations, "unweighted_asset_risk_score": portfolio.get("portfolio_risk_score")}
    steps.append(AgentStep("PortfolioRiskEngine", "weighted volatility, drawdown, VaR and covariance contribution", risk_output, 0.91))

    stress = stress_test_portfolio(frames, weights, market_shock)
    steps.append(AgentStep("StressTester", "transparent beta-weighted market shock analysis", stress, 0.88))

    allocation = _allocation_candidates(market, backtests)
    risk_notes = [
        "single risky asset target is capped at 20%",
        "cash residual is explicit rather than hidden",
        "weights are evidence-ranked heuristics, not optimized return promises",
    ]
    steps.append(AgentStep("AllocationOptimizer", "risk-capped evidence-ranked allocation synthesis", {"targets": allocation, "rules": risk_notes}, 0.76))

    compact = {
        "inputs": {"symbols": symbols, "weights": weights, "market_shock": market_shock, "days": days},
        "market": {k: {"close": v["close"], "trend": v["trend_score"], "rsi": v["rsi_14"], "sharpe": v["sharpe"], "volatility": v["volatility"], "verdict": v["verdict"], "evidence": v["evidence"]} for k, v in market.items()},
        "catalysts": catalysts.get("items", [])[:10],
        "weighted_portfolio": weighted,
        "stress": stress,
        "allocation": allocation,
        "backtest_leaders": {k: v.get("best", {}) for k, v in backtests.items()},
    }
    system = (
        "You are the investment-committee reasoning layer for an institutional quantitative research copilot. "
        "Use only the supplied evidence. Be concise, numeric, explicit about uncertainty, and never promise returns."
    )
    committee_prompt = (
        "Return only valid JSON with keys risk_stance, primary_opportunity, primary_risk, "
        "allocation_adjustments, invalidation_triggers, and evidence_caveats. Ground every field in the evidence. "
        "Keep every string under 140 characters, use at most 3 array items, and keep the complete JSON under 300 tokens. "
        "JSON evidence: " + str(compact)
    )
    committee_llm = None
    committee = {}
    committee_attempts = 0
    for attempt in range(2):
        committee_attempts = attempt + 1
        retry_prompt = committee_prompt if attempt == 0 else (
            "Return only complete compact valid JSON, no markdown, with keys risk_stance, primary_opportunity, primary_risk, "
            "allocation_adjustments, invalidation_triggers, and evidence_caveats. Use one short sentence per string, "
            "at most 2 array items, and finish before 220 tokens. JSON evidence: " + str(compact)
        )
        committee_llm = complete_named_provider("nebius-token-factory", system, retry_prompt, max_tokens=760, timeout=35)
        committee = _json_object(committee_llm.text)
        if committee:
            break
    committee_output = {
        "structured_committee": committee or {
            "risk_stance": "evidence-selective",
            "primary_opportunity": "strongest risk-adjusted trend candidates",
            "primary_risk": "stress sensitivity and covariance concentration",
            "allocation_adjustments": "keep deterministic caps and explicit cash residual",
            "invalidation_triggers": ["trend deterioration", "volatility expansion", "drawdown beyond stress estimate"],
            "evidence_caveats": ["deterministic fallback used because direct Nebius inference was unavailable"],
        },
        "provider": committee_llm.provider if committee_llm.text and committee else "deterministic-local-reasoner",
        "model": committee_llm.model if committee_llm.text and committee else None,
        "parse_success": bool(committee),
        "attempts": committee_attempts,
        "error": None if committee else (committee_llm.error or "invalid-or-incomplete-json-response"),
    }
    steps.append(AgentStep("RiskCommittee", "direct Nebius structured risk reasoning constrained by deterministic evidence", committee_output, 0.84 if committee else 0.66))
    compact["risk_committee"] = committee_output["structured_committee"]

    prompt = (
        "Write the final decision memo with sections: thesis, evidence, portfolio risk, stress response, allocation stance, "
        "and invalidation checks. Incorporate the structured RiskCommittee output, but correct any unsupported or unclear claim. "
        "Keep the memo under 650 words and finish every section completely; never end mid-sentence or mid-bullet. "
        "Do not mention these instructions or state that sections are complete. "
        "JSON evidence: " + str(compact)
    )
    review = complete_named_provider("nebius-token-factory", system, prompt, max_tokens=1400, timeout=45)
    llm = review
    memo = review.text
    if not memo:
        top_drivers = ", ".join(f"{row['symbol']} {row['shock']:.2%}" for row in stress.get("positions", [])[:3]) or "no stress drivers"
        memo = (
            "Deterministic investment-committee memo\n"
            f"Portfolio risk score: {weighted.get('risk_score', 'n/a')}; annualized volatility {weighted.get('volatility', 0):.2%}; "
            f"maximum drawdown {weighted.get('max_drawdown', 0):.2%}; 95 percent daily VaR {weighted.get('var_95', 0):.2%}.\n"
            f"A {market_shock:.1%} market shock is estimated at {stress.get('portfolio_impact', 0):.2%}, driven by {top_drivers}.\n"
            "Allocation stance: " + "; ".join(f"{row['symbol']} {row['target_weight']:.1%}" for row in allocation) + ".\n"
            "Invalidation checks: trend deterioration, volatility expansion, drawdown beyond the stress estimate, and backtest degradation after transaction costs."
        )
    memo_used = bool(review and review.text)
    committee_used = bool(committee)
    writer_output = {
        "memo": memo,
        "provider": review.provider if memo_used else "deterministic-local-reasoner",
        "model": review.model if memo_used else None,
        "direct_nebius": memo_used or committee_used,
        "memo_generated_by_nebius": memo_used,
        "structured_committee_by_nebius": committee_used,
        "two_pass_committee_review": memo_used and committee_used,
        "nebius_key_configured": bool(os.getenv("NEBIUS_API_KEY")),
        "error": None if memo_used else review.error,
    }
    steps.append(AgentStep("ReportWriter", "direct Nebius Token Factory memo and committee review", writer_output, 0.86 if memo and writer_output["direct_nebius"] else 0.70))

    return {
        "network": "nebius-quant-copilot/v2",
        "symbols": symbols,
        "inputs": {"weights": weights, "market_shock": market_shock, "days": days},
        "sources": sources,
        "nebius": {
            "base_url": os.getenv("NEBIUS_BASE_URL", "https://api.tokenfactory.nebius.com/v1/"),
            "model": os.getenv("NEBIUS_MODEL", "nvidia/Nemotron-3.5-Super-VL"),
            "direct_token_factory": bool(writer_output["direct_nebius"]),
            "configured": bool(os.getenv("NEBIUS_API_KEY")),
        },
        "partner_integrations": {"tavily": {"configured": catalysts.get("provider") == "tavily", "role": "current catalyst retrieval"}, "marketaux": {"configured": catalysts.get("provider") == "marketaux", "role": "finance-news fallback catalyst retrieval"}},
        "steps": [asdict(step) for step in steps],
        "summary": memo,
    }
