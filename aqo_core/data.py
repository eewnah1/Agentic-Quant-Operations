from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone
from typing import Iterable

import numpy as np
import pandas as pd

TRADING_DAYS = 252


def synthetic_ohlcv(symbol: str, days: int = 180, seed: int | None = None) -> pd.DataFrame:
    """Create deterministic, realistic fallback market data when network data is unavailable."""
    rng = np.random.default_rng(seed if seed is not None else abs(hash(symbol)) % (2**32))
    dates = pd.bdate_range(end=datetime.now(timezone.utc).date(), periods=days)
    drift = 0.00035 + (abs(hash(symbol)) % 17 - 8) / 100000
    vol = 0.014 + (abs(hash(symbol[::-1])) % 11) / 1000
    shocks = rng.normal(drift, vol, days)
    # Add mild regime structure so momentum/risk analytics are meaningful.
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


def load_ohlcv(symbol: str, days: int = 180) -> tuple[pd.DataFrame, str]:
    """Load daily OHLCV data; return (frame, source). Uses yfinance when available."""
    symbol = symbol.upper().strip()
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
        )
        if isinstance(frame.columns, pd.MultiIndex):
            frame.columns = frame.columns.get_level_values(0)
        frame = frame.dropna().tail(days)
        if not frame.empty and "Close" in frame:
            return frame, "yfinance"
    except Exception:
        pass
    return synthetic_ohlcv(symbol, days), "deterministic-synthetic"


def load_many(symbols: Iterable[str], days: int = 180) -> tuple[dict[str, pd.DataFrame], dict[str, str]]:
    frames, sources = {}, {}
    for symbol in symbols:
        frame, source = load_ohlcv(symbol, days)
        frames[symbol.upper()] = frame
        sources[symbol.upper()] = source
    return frames, sources
