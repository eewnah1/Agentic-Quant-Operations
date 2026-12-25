#!/usr/bin/env python3
"""Refresh the static browser market-data snapshot used by the agentic-web demo."""

import json
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "apps" / "agentic-web" / "market-snapshot.json"
SYMBOLS = ["SPY", "QQQ", "DIA", "IWM", "AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "TLT", "GLD", "BTC-USD", "ETH-USD"]
HOSTS = ["query1.finance.yahoo.com", "query2.finance.yahoo.com"]


def fetch_symbol(symbol: str) -> dict:
    errors = []
    for host in HOSTS:
        url = f"https://{host}/v8/finance/chart/{symbol}"
        try:
            response = requests.get(
                url,
                params={"range": "9mo", "interval": "1d", "includePrePost": "false"},
                headers={"User-Agent": "Mozilla/5.0 QuantOps research snapshot"},
                timeout=25,
            )
            if response.status_code != 200:
                errors.append(f"{host}: HTTP {response.status_code}")
                continue
            result = response.json().get("chart", {}).get("result") or []
            if not result:
                errors.append(f"{host}: empty result")
                continue
            row = result[0]
            timestamps = row.get("timestamp") or []
            quote = (row.get("indicators", {}).get("quote") or [{}])[0]
            closes = quote.get("close") or []
            points = [
                {"t": int(ts), "close": round(float(close), 4)}
                for ts, close in zip(timestamps, closes)
                if close is not None
            ]
            if len(points) < 80:
                errors.append(f"{host}: only {len(points)} points")
                continue
            return {
                "symbol": symbol,
                "currency": row.get("meta", {}).get("currency", "USD"),
                "exchange": row.get("meta", {}).get("exchangeName", ""),
                "points": points[-190:],
            }
        except Exception as exc:  # network and schema variance should not stop other symbols
            errors.append(f"{host}: {type(exc).__name__}")
        time.sleep(0.15)
    raise RuntimeError(f"{symbol}: {'; '.join(errors)}")


def main() -> None:
    symbols = {}
    failures = {}
    for symbol in SYMBOLS:
        try:
            data = fetch_symbol(symbol)
            symbols[symbol] = data
            print(f"{symbol}: {len(data['points'])} points")
        except Exception as exc:
            failures[symbol] = str(exc)
            print(f"{symbol}: failed: {exc}")
    if len(symbols) < 8:
        raise SystemExit(f"too few symbols refreshed: {sorted(symbols)}")
    payload = {
        "version": 1,
        "source": "Yahoo Finance public chart endpoint snapshot",
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "symbols": symbols,
        "failures": failures,
    }
    OUT.write_text(json.dumps(payload, separators=(",", ":")) + "\n")
    print(f"wrote {OUT} ({len(symbols)} symbols)")


if __name__ == "__main__":
    main()
