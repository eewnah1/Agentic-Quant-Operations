from __future__ import annotations

import json
import math
import time
import zlib
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd

TRADING_DAYS = 252
ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT_PATH = ROOT / "apps" / "agentic-web" / "market-snapshot.json"
FRAME_CACHE_TTL_SECONDS = 6 * 60 * 60
_frame_cache: dict[tuple[str, int], tuple[float, pd.DataFrame, str]] = {}
_snapshot_cache: tuple[float, dict] | None = None


def _stable_seed(symbol: str) -> int:
    return zlib.crc32(symbol.upper().encode()) % (2**32)


def synthetic_ohlcv(symbol: str, days: int = 180, seed: int | None = None) -> pd.DataFrame:
    """Create deterministic, realistic fallback market data when network data is unavailable."""
    rng = np.random.default_rng(seed if seed is not None else _stable_seed(symbol))
    dates = pd.bdate_range(end=datetime.now(timezone.utc).date(), periods=days)
    drift = 0.00035 + (_stable_seed(symbol) % 17 - 8) / 100000
    vol = 0.014 + (_stable_seed(symbol[::-1]) % 11) / 1000
    shocks = rng.normal(drift, vol, days)
    if days > 80:
        shocks[days // 3 : days // 3 + 18] += 0.004
        shocks[-25:-10] -= 0.0025
    close = 100 * np.exp(np.cumsum(shocks))
    open_ = close * (1 + rng.normal(0, 0.002, days))
    high = np.maximum(open_, close) * (1 + np.abs(rng.normal(0, 0.004, days)))
    low = np.minimum(open_, close) * (1 - np.abs(rng.normal(0, 0.004, days)))
    volume = rng.integers(500_000, 8_000_000, days)
    return pd.DataFrame(
        {"Open": open_, "High": high, "Low": low, "Close": close, "Volume": volume}, index=dates
    )


def _market_snapshot() -> dict:
    global _snapshot_cache
    now = time.time()
    if _snapshot_cache and now - _snapshot_cache[0] < 300:
        return _snapshot_cache[1]
    try:
        data = json.loads(SNAPSHOT_PATH.read_text())
    except Exception:
        data = {}
    _snapshot_cache = (now, data)
    return data


def snapshot_ohlcv(symbol: str, days: int = 180) -> pd.DataFrame | None:
    """Build an OHLCV-compatible frame from the repository's GitHub-refreshed market snapshot."""
    row = (_market_snapshot().get("symbols") or {}).get(symbol.upper())
    points = (row or {}).get("points") or []
    if len(points) < 30:
        return None
    tail = points[-days:]
    close = pd.Series([float(p["close"]) for p in tail], dtype=float)
    index = pd.to_datetime([int(p["t"]) for p in tail], unit="s", utc=True).date
    frame = pd.DataFrame(
        {
            "Open": close.values,
            "High": close.values * 1.001,
            "Low": close.values * 0.999,
            "Close": close.values,
            "Volume": 1_000_000,
        },
        index=index,
    )
    return frame.dropna()


def load_ohlcv(symbol: str, days: int = 180) -> tuple[pd.DataFrame, str]:
    """Load daily OHLCV data with a bounded-latency fallback chain for voice use."""
    symbol = symbol.upper().strip()
    cache_key = (symbol, int(days))
    cached = _frame_cache.get(cache_key)
    now = time.time()
    if cached and now - cached[0] < FRAME_CACHE_TTL_SECONDS:
        return cached[1].copy(), cached[2]

    frame = snapshot_ohlcv(symbol, days)
    if frame is not None and not frame.empty:
        result = (frame, "github-market-snapshot")
    else:
        result = None
        try:
            import yfinance as yf

            end = datetime.now(timezone.utc)
            start = end - timedelta(days=int(days * 1.65) + 10)
            frame = yf.download(
                symbol,
                start=start.date().isoformat(),
                end=end.date().isoformat(),
                progress=False,
                auto_adjust=True,
                threads=False,
                timeout=6,
            )
            if isinstance(frame.columns, pd.MultiIndex):
                frame.columns = frame.columns.get_level_values(0)
            frame = frame.dropna().tail(days)
            if not frame.empty and "Close" in frame:
                result = (frame, "yfinance")
        except Exception:
            pass
        if result is None:
            result = (synthetic_ohlcv(symbol, days), "deterministic-synthetic")

    _frame_cache[cache_key] = (now, result[0].copy(), result[1])
    return result


def load_many(symbols: Iterable[str], days: int = 180) -> tuple[dict[str, pd.DataFrame], dict[str, str]]:
    frames, sources = {}, {}
    for symbol in symbols:
        frame, source = load_ohlcv(symbol, days)
        frames[symbol.upper()] = frame
        sources[symbol.upper()] = source
    return frames, sources
