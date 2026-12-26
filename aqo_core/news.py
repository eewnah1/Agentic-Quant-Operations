from __future__ import annotations

import os
import time
from typing import Any

import httpx


def tavily_catalysts(symbols: list[str], max_results_per_symbol: int = 2, timeout: int = 8) -> dict[str, Any]:
    """Fetch current public catalyst context through Tavily when configured.

    The integration is deliberately optional and server-side. Missing credentials are
    represented as an explicit state rather than an exception so offline demos remain reliable.
    """
    key = os.getenv("TAVILY_API_KEY")
    if not key:
        return {"configured": False, "provider": "tavily", "items": [], "note": "TAVILY_API_KEY not configured"}
    items = []
    errors = []
    started = time.time()
    for symbol in symbols[:6]:
        try:
            response = httpx.post(
                "https://api.tavily.com/search",
                json={
                    "api_key": key,
                    "query": f"{symbol} stock latest earnings guidance analyst catalyst market news",
                    "search_depth": "basic",
                    "topic": "news",
                    "max_results": max_results_per_symbol,
                    "include_answer": False,
                },
                timeout=timeout,
            )
            if response.status_code != 200:
                errors.append(f"{symbol}:http-{response.status_code}")
                continue
            for row in response.json().get("results", [])[:max_results_per_symbol]:
                items.append(
                    {
                        "symbol": symbol,
                        "title": row.get("title", ""),
                        "url": row.get("url", ""),
                        "content": (row.get("content") or "")[:360],
                        "published_date": row.get("published_date"),
                        "score": row.get("score"),
                    }
                )
        except Exception as exc:
            errors.append(f"{symbol}:{str(exc)[:80]}")
    return {
        "configured": True,
        "provider": "tavily",
        "items": items,
        "errors": errors,
        "latency_ms": int((time.time() - started) * 1000),
    }
