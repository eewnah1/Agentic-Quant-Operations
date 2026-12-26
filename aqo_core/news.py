from __future__ import annotations

import os
import time
from typing import Any

import httpx


def _item(symbol: str, title: str, url: str, content: str, published: str | None, score: float | None = None, sentiment: float | None = None) -> dict[str, Any]:
    return {
        "symbol": symbol,
        "title": title or "",
        "url": url or "",
        "content": (content or "")[:360],
        "published_date": published,
        "score": score,
        "sentiment_score": sentiment,
    }


def _tavily(symbols: list[str], key: str, max_results_per_symbol: int, timeout: int) -> dict[str, Any]:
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
                items.append(_item(symbol, row.get("title", ""), row.get("url", ""), row.get("content") or "", row.get("published_date"), row.get("score")))
        except Exception as exc:
            errors.append(f"{symbol}:{str(exc)[:80]}")
    return {"configured": True, "provider": "tavily", "items": items, "errors": errors, "latency_ms": int((time.time() - started) * 1000)}


def _marketaux(symbols: list[str], key: str, timeout: int) -> dict[str, Any]:
    started = time.time()
    try:
        response = httpx.get(
            "https://api.marketaux.com/v1/news/all",
            params={
                "symbols": ",".join(symbols[:6]),
                "filter_entities": "true",
                "language": "en",
                "limit": 10,
                "api_token": key,
            },
            timeout=timeout,
        )
        if response.status_code != 200:
            return {"configured": True, "provider": "marketaux", "items": [], "errors": [f"http-{response.status_code}"], "latency_ms": int((time.time() - started) * 1000)}
        items = []
        for row in response.json().get("data", []):
            entities = row.get("entities") or []
            requested = [e for e in entities if (e.get("symbol") or "").upper() in symbols]
            entity = max(requested or entities, key=lambda e: e.get("match_score") or 0, default={})
            symbol = (entity.get("symbol") or symbols[0]).upper()
            items.append(
                _item(
                    symbol,
                    row.get("title", ""),
                    row.get("url", ""),
                    row.get("description") or row.get("snippet") or "",
                    row.get("published_at"),
                    entity.get("match_score"),
                    entity.get("sentiment_score"),
                )
            )
        return {"configured": True, "provider": "marketaux", "items": items, "errors": [], "latency_ms": int((time.time() - started) * 1000)}
    except Exception as exc:
        return {"configured": True, "provider": "marketaux", "items": [], "errors": [str(exc)[:120]], "latency_ms": int((time.time() - started) * 1000)}


def tavily_catalysts(symbols: list[str], max_results_per_symbol: int = 2, timeout: int = 8) -> dict[str, Any]:
    """Fetch current public catalyst context through configured server-side providers.

    Tavily is preferred because it is a hackathon partner integration. MarketAux is a
    finance-specific fallback already available to the project. Missing credentials are
    explicit rather than exceptional so offline demos remain reliable.
    """
    tavily_key = os.getenv("TAVILY_API_KEY")
    if tavily_key:
        return _tavily(symbols, tavily_key, max_results_per_symbol, timeout)
    marketaux_key = os.getenv("MARKETAUX_API_KEY")
    if marketaux_key:
        return _marketaux(symbols, marketaux_key, timeout)
    return {"configured": False, "provider": "none", "items": [], "note": "TAVILY_API_KEY or MARKETAUX_API_KEY not configured"}
