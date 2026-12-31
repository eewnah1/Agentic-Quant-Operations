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
        "model": "nvidia/Nemotron-3.5-Super-VL",
    },
    {
        "name": "transwarp-tokenhub",
        "key_env": "OPENAI_API_KEY",
        "base_env": "TRANSWARP_TOKENHUB_BASE_URL",
        "base": "https://console.transwarp-cloud.com/tokenhub/v1",
        "model_env": "TRANSWARP_MODEL",
        "model": "glm-5.3-flash",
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


def complete_named_provider(provider_name: str, system: str, user: str, max_tokens: int = 900, timeout: int = 45) -> LLMResult:
    """Call one configured OpenAI-compatible provider directly, with no cross-provider fallback."""
    provider = next((p for p in PROVIDERS if p["name"] == provider_name), None)
    if provider is None:
        return LLMResult(None, provider_name, error="provider-not-defined")
    key = os.getenv(provider["key_env"])
    if not key:
        return LLMResult(None, provider_name, error=f"{provider['key_env']}-not-configured")
    model = os.getenv(provider["model_env"], provider["model"])
    try:
        from openai import OpenAI

        client = OpenAI(
            base_url=os.getenv(provider["base_env"], provider["base"]),
            api_key=key,
            timeout=timeout,
            max_retries=0,
        )
        request = {
            "model": model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "temperature": 0.22,
            "max_tokens": max_tokens,
        }
        if provider_name == "nebius-token-factory":
            request["extra_body"] = {"chat_template_kwargs": {"enable_thinking": False}}
        response = client.chat.completions.create(**request)
        text = response.choices[0].message.content if response.choices else ""
        return LLMResult(text=text, provider=provider_name, model=model)
    except Exception as exc:
        return LLMResult(None, provider_name, model=model, error=str(exc)[:240])


def complete(system: str, user: str, max_tokens: int = 900, prefer: str | None = None, timeout: int = 45, use_free_fallback: bool = True) -> LLMResult:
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
            request = {
                "model": model,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                "temperature": 0.25,
                "max_tokens": max_tokens,
            }
            if provider["name"] == "nebius-token-factory":
                request["extra_body"] = {"chat_template_kwargs": {"enable_thinking": False}}
            response = client.chat.completions.create(**request)
            text = response.choices[0].message.content if response.choices else ""
            if text and text.strip():
                return LLMResult(text=text, provider=provider["name"], model=model)
            last = f"{provider['name']}-empty-response"
        except Exception as exc:
            last = str(exc)[:240]
            continue
    if use_free_fallback and os.getenv("ENABLE_POLLINATIONS_FALLBACK", "1") != "0":
        try:
            import httpx

            response = httpx.post(
                "https://text.pollinations.ai/",
                json={
                    "messages": [{"role": "system", "content": system}, {"role": "user", "content": user[:9000]}],
                    "model": "openai-fast",
                },
                timeout=min(max(timeout, 3), 12),
            )
            if response.status_code == 200 and response.text.strip():
                return LLMResult(text=response.text.strip(), provider="pollinations-nemotron-free", model="nemotron-3.5-lightning")
            last = f"pollinations-status-{response.status_code}"
        except Exception as exc:
            last = str(exc)[:240]
    return LLMResult(None, "deterministic-local-reasoner", error=locals().get("last"))
