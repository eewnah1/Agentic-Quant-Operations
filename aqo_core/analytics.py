from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd

TRADING_DAYS = 252


def _close(frame: pd.DataFrame) -> pd.Series:
    return frame["Close"].astype(float).dropna()


def returns(frame: pd.DataFrame) -> pd.Series:
    return _close(frame).pct_change().dropna()


def max_drawdown(series: pd.Series) -> float:
    curve = (1 + series.fillna(0)).cumprod()
    peak = curve.cummax()
    dd = curve / peak - 1
    return float(dd.min()) if len(dd) else 0.0


def risk_metrics(frame: pd.DataFrame) -> dict[str, float]:
    r = returns(frame)
    if r.empty:
        return {"volatility": 0, "sharpe": 0, "max_drawdown": 0, "var_95": 0, "var_99": 0}
    vol = float(r.std() * math.sqrt(TRADING_DAYS))
    sharpe = float((r.mean() * TRADING_DAYS) / (r.std() * math.sqrt(TRADING_DAYS) + 1e-12))
    return {
        "volatility": round(vol, 4),
        "sharpe": round(sharpe, 3),
        "max_drawdown": round(max_drawdown(r), 4),
        "var_95": round(float(np.quantile(r, 0.05)), 4),
        "var_99": round(float(np.quantile(r, 0.01)), 4),
    }


def technical_snapshot(frame: pd.DataFrame) -> dict[str, Any]:
    close = _close(frame)
    if close.empty:
        return {}
    out: dict[str, Any] = {"close": round(float(close.iloc[-1]), 4)}
    for n in (5, 20, 50, 100):
        if len(close) >= n:
            out[f"sma_{n}"] = round(float(close.tail(n).mean()), 4)
            out[f"return_{n}d"] = round(float(close.iloc[-1] / close.iloc[-n] - 1), 4)
    delta = close.diff()
    gain = delta.clip(lower=0).rolling(14).mean()
    loss = (-delta.clip(upper=0)).rolling(14).mean()
    rs = gain / (loss + 1e-12)
    rsi = 100 - (100 / (1 + rs))
    out["rsi_14"] = round(float(rsi.iloc[-1]), 2) if not np.isnan(rsi.iloc[-1]) else 50.0
    r = returns(frame)
    out.update(risk_metrics(frame))
    if len(r) >= 20:
        out["realized_vol_20d"] = round(float(r.tail(20).std() * math.sqrt(TRADING_DAYS)), 4)
    trend_score = 0.0
    if "sma_20" in out:
        trend_score += 1 if out["close"] > out["sma_20"] else -1
    if "sma_50" in out:
        trend_score += 1 if out.get("sma_20", 0) > out["sma_50"] else -1
    if "return_20d" in out:
        trend_score += max(-1.5, min(1.5, out["return_20d"] * 20))
    out["trend_score"] = round(trend_score, 2)
    return out


def momentum_backtest(frame: pd.DataFrame, fast: int = 10, slow: int = 40) -> dict[str, Any]:
    close = _close(frame)
    if len(close) < slow + 5:
        return {"error": "not enough data"}
    fast_ma = close.rolling(fast).mean()
    slow_ma = close.rolling(slow).mean()
    signal = (fast_ma > slow_ma).astype(int).shift(1).fillna(0)
    strat = returns(frame).mul(signal).dropna()
    buyhold = returns(frame).reindex(strat.index).fillna(0)
    equity = (1 + strat).cumprod()
    bench = (1 + buyhold).cumprod()
    ann_ret = float((equity.iloc[-1] ** (TRADING_DAYS / max(1, len(strat)))) - 1)
    bench_ret = float((bench.iloc[-1] ** (TRADING_DAYS / max(1, len(bench)))) - 1)
    return {
        "fast": fast,
        "slow": slow,
        "total_return": round(float(equity.iloc[-1] - 1), 4),
        "benchmark_return": round(float(bench.iloc[-1] - 1), 4),
        "annualized_return": round(ann_ret, 4),
        "benchmark_annualized": round(bench_ret, 4),
        "sharpe": round(float((strat.mean() * TRADING_DAYS) / (strat.std() * math.sqrt(TRADING_DAYS) + 1e-12)), 3),
        "max_drawdown": round(max_drawdown(strat), 4),
        "exposure": round(float(signal.mean()), 3),
        "trades": int((signal.diff().abs() > 0).sum()),
        "equity_tail": [round(float(x), 4) for x in equity.tail(30).tolist()],
        "benchmark_tail": [round(float(x), 4) for x in bench.tail(30).tolist()],
    }


def portfolio_snapshot(frames: dict[str, pd.DataFrame]) -> dict[str, Any]:
    rows = []
    closes = []
    for symbol, frame in frames.items():
        snap = technical_snapshot(frame)
        if not snap:
            continue
        rows.append({"symbol": symbol, **snap})
        closes.append(_close(frame).rename(symbol))
    correlation = {}
    if len(closes) > 1:
        prices = pd.concat(closes, axis=1).dropna()
        corr = prices.pct_change().dropna().corr().round(3)
        correlation = {k: {kk: float(vv) for kk, vv in v.items()} for k, v in corr.to_dict().items()}
    avg_vol = float(np.mean([r.get("volatility", 0) for r in rows])) if rows else 0
    avg_sharpe = float(np.mean([r.get("sharpe", 0) for r in rows])) if rows else 0
    risk_score = max(0, min(100, round(avg_vol * 180 + max(0, -avg_sharpe) * 12)))
    return {"assets": rows, "correlation": correlation, "portfolio_risk_score": risk_score}


def weighted_portfolio_snapshot(frames: dict[str, pd.DataFrame], weights: dict[str, float]) -> dict[str, Any]:
    """Risk analytics for a weighted portfolio using aligned daily returns.

    Weights may be percentages or fractions. A CASH weight is treated as zero-risk
    and excluded from market returns while remaining in the reported allocation.
    """
    clean = {k.upper(): max(0.0, float(v)) for k, v in weights.items() if float(v) > 0}
    total = sum(clean.values())
    if not clean or total <= 0:
        return {"error": "portfolio weights are empty"}
    clean = {k: v / total for k, v in clean.items()}
    cash_weight = clean.get("CASH", 0.0)
    market_weights = {k: v for k, v in clean.items() if k != "CASH" and k in frames}
    market_total = sum(market_weights.values())
    if not market_weights or market_total <= 0:
        return {"error": "no market positions match available data", "cash_weight": round(cash_weight, 4)}

    normalized = {k: v / market_total for k, v in market_weights.items()}
    series = []
    for symbol, weight in normalized.items():
        series.append(returns(frames[symbol]).rename(symbol))
    aligned = pd.concat(series, axis=1).dropna()
    if aligned.empty:
        return {"error": "not enough overlapping market history"}
    weight_vector = pd.Series(normalized)
    port_returns = aligned.mul(weight_vector, axis=1).sum(axis=1)
    frame = pd.DataFrame({"Close": (1 + port_returns).cumprod() * 100})
    metrics = risk_metrics(frame)
    ann_return = float((1 + port_returns).prod() ** (TRADING_DAYS / max(1, len(port_returns))) - 1)

    covariance = aligned.cov() * TRADING_DAYS
    port_variance = float(weight_vector @ covariance @ weight_vector) if len(weight_vector) > 1 else float(covariance.iloc[0, 0])
    contributions = {}
    if port_variance > 0:
        marginal = covariance @ weight_vector
        contributions = {
            symbol: round(float(weight_vector[symbol] * marginal[symbol] / port_variance), 4)
            for symbol in weight_vector.index
        }
    weighted_vol = float(np.sum(weight_vector * aligned.std() * math.sqrt(TRADING_DAYS)))
    diversification_benefit = weighted_vol - metrics.get("volatility", 0)
    risk_score = max(0, min(100, round(metrics.get("volatility", 0) * 180 + abs(metrics.get("max_drawdown", 0)) * 80)))
    return {
        "weights": {k: round(v, 4) for k, v in clean.items()},
        "cash_weight": round(cash_weight, 4),
        "annualized_return": round(ann_return, 4),
        "volatility": metrics.get("volatility", 0),
        "sharpe": metrics.get("sharpe", 0),
        "max_drawdown": metrics.get("max_drawdown", 0),
        "var_95": metrics.get("var_95", 0),
        "var_99": metrics.get("var_99", 0),
        "risk_score": risk_score,
        "risk_contributions": contributions,
        "diversification_benefit": round(float(diversification_benefit), 4),
        "observations": int(len(port_returns)),
    }


def stress_test_portfolio(
    frames: dict[str, pd.DataFrame],
    weights: dict[str, float],
    market_shock: float = -0.05,
) -> dict[str, Any]:
    """Estimate a first-order beta-weighted market shock.

    This is deliberately transparent and approximate: betas are measured against
    SPY when available, otherwise against the first portfolio asset. It is a stress
    estimate, not a forecast.
    """
    clean = {k.upper(): max(0.0, float(v)) for k, v in weights.items() if float(v) > 0 and k.upper() != "CASH"}
    total = sum(clean.values())
    if not clean or total <= 0:
        return {"error": "portfolio weights are empty"}
    weights_norm = {k: v / total for k, v in clean.items() if k in frames}
    benchmark_symbol = "SPY" if "SPY" in frames else next(iter(frames))
    benchmark = returns(frames[benchmark_symbol])
    rows = []
    impact = 0.0
    for symbol, weight in weights_norm.items():
        asset = returns(frames[symbol])
        aligned = pd.concat([asset, benchmark], axis=1, keys=["asset", "benchmark"]).dropna()
        if len(aligned) > 10 and float(aligned["benchmark"].var()) > 0:
            beta = float(aligned["asset"].cov(aligned["benchmark"]) / aligned["benchmark"].var())
        else:
            beta = 1.0
        beta = max(-1.5, min(2.5, beta))
        shock = weight * beta * market_shock
        impact += shock
        rows.append({"symbol": symbol, "weight": round(weight, 4), "beta": round(beta, 3), "shock": round(shock, 4)})
    rows.sort(key=lambda row: row["shock"])
    cash_weight = sum(max(0.0, float(v)) for k, v in weights.items() if k.upper() == "CASH") / max(1e-9, sum(float(v) for v in weights.values()))
    impact *= 1 - min(0.95, cash_weight)
    severity = "severe" if impact <= -0.055 else "elevated" if impact <= -0.03 else "moderate" if impact <= -0.012 else "contained"
    return {
        "market_shock": round(float(market_shock), 4),
        "portfolio_impact": round(float(impact), 4),
        "severity": severity,
        "positions": rows,
        "largest_driver": rows[0]["symbol"] if rows else None,
        "cash_weight": round(float(cash_weight), 4),
        "assumption": "beta-weighted first-order estimate against SPY or the first available portfolio asset",
    }
