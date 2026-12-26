from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any


@dataclass
class LLMResult:
    text: str | None
    provider: str
    model: str | None = None
    error: str | None = None


PROVIDERS = [
    {
        "name": "nebius-token-factory",
        "key_env": "NEBIUS_API_KEY",
        "base_env": "NEBIUS_BASE_URL",
        "base": "https://api.tokenfactory.nebius.com/v1/",
        "model_env": "NEBIUS_MODEL",
        "model": "moonshotai/Kimi-K2.5",
    },
    {
        "name": "transwarp-tokenhub",
        "key_env": "OPENAI_API_KEY",
        "base_env": "TRANSWARP_TOKENHUB_BASE_URL",
        "base": "https://console.transwarp-cloud.com/tokenhub/v1",
        "model_env": "TRANSWARP_MODEL",
        "model": "GLM-5.3-Flash",
    },
    {
        "name": "omniakey",
        "key_env": "openAI2_API_KEY",
        "base_env": "OMNIAKEY_BASE_URL",
        "base": "https://api.omniakey.com/v1",
        "model_env": "OMNIAKEY_MODEL",
        "model": "gemini-3.8-flash",
    },
]


def llm_status() -> dict[str, Any]:
    return {
        "configured": [p["name"] for p in PROVIDERS if os.getenv(p["key_env"])],
        "preferred": "nebius-token-factory",
        "fallback": "deterministic-local-reasoner",
    }


def complete(system: str, user: str, max_tokens: int = 900, prefer: str | None = None, timeout: int = 45) -> LLMResult:
    """Call the first configured OpenAI-compatible provider. Never raises for missing config."""
    providers = sorted(PROVIDERS, key=lambda p: 0 if prefer and p["name"] == prefer else 1)
    try:
        from openai import OpenAI
    except Exception as exc:
        return LLMResult(None, "none", error=f"openai package unavailable: {exc}")
    for provider in providers:
        key = os.getenv(provider["key_env"])
        if not key:
            continue
        model = os.getenv(provider["model_env"], provider["model"])
        try:
            client = OpenAI(
                base_url=os.getenv(provider["base_env"], provider["base"]),
                api_key=key,
                timeout=timeout,
                max_retries=0,
            )
            response = client.chat.completions.create(
                model=model,
                messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
                temperature=0.25,
                max_tokens=max_tokens,
            )
            text = response.choices[0].message.content if response.choices else ""
            return LLMResult(text=text, provider=provider["name"], model=model)
        except Exception as exc:
            last = str(exc)[:240]
            continue
    return LLMResult(None, "deterministic-local-reasoner", error=locals().get("last"))
