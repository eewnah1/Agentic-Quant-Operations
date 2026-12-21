from __future__ import annotations

import html
import os
from pathlib import Path
from typing import Any

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from aqo_core.agents import run_research_network
from aqo_core.llm import complete, llm_status

ROOT = Path(__file__).parent
app = FastAPI(title="Agentic Quant Operations", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


class AnalyzeRequest(BaseModel):
    symbols: list[str] = Field(default_factory=lambda: ["SPY", "QQQ", "AAPL"])
    days: int = 180


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "service": "agentic-quant-operations", "llm": llm_status()}


@app.post("/api/analyze")
def analyze(req: AnalyzeRequest) -> dict[str, Any]:
    return run_research_network(req.symbols, min(max(req.days, 60), 500))


@app.get("/api/analyze")
def analyze_get(symbols: str = "SPY,QQQ,AAPL", days: int = 180) -> dict[str, Any]:
    return run_research_network([s.strip() for s in symbols.split(",")], min(max(days, 60), 500))


def _static_page(path: str) -> FileResponse:
    return FileResponse(ROOT / path)


@app.get("/", response_class=HTMLResponse)
def home() -> HTMLResponse:
    return HTMLResponse(
        """
        <html><head><title>Agentic Quant Operations</title><meta name='viewport' content='width=device-width,initial-scale=1'><style>body{font-family:Inter,system-ui;background:#07111f;color:white;margin:0;display:grid;place-items:center;min-height:100vh}a{color:#69d2ff}.card{max-width:760px;padding:42px;border:1px solid #24405e;border-radius:24px;background:#0c1b2d;box-shadow:0 20px 80px #0008}</style></head>
        <body><main class='card'><h1>Agentic Quant Operations</h1><p>One shared quantitative-agent core powering five hackathon experiences.</p><ul><li><a href='/nebius/'>Nebius research copilot</a></li><li><a href='/agentic/'>Open agentic web network</a></li><li><a href='/cloud9/'>Cloud9 Clutch Control mini-game</a></li><li><a href='/docs'>API documentation</a></li></ul></main></body></html>
        """
    )


@app.get("/nebius/")
def nebius() -> FileResponse:
    return _static_page("apps/nebius/index.html")


@app.get("/agentic/")
def agentic() -> FileResponse:
    return _static_page("apps/agentic-web/index.html")


@app.get("/cloud9/")
def cloud9() -> FileResponse:
    return _static_page("apps/cloud9/index.html")


@app.get("/agent-network.json")
def agent_network() -> FileResponse:
    return _static_page("apps/agentic-web/agent-network.json")


@app.get("/.well-known/agent-network.json")
def agent_network_well_known() -> FileResponse:
    return _static_page("apps/agentic-web/agent-network.json")


# Twilio Conversation Relay entrypoint. Set PUBLIC_BASE_URL to the deployed HTTPS origin.
@app.api_route("/twilio/twiml", methods=["GET", "POST"])
def twiml() -> Response:
    base = os.getenv("PUBLIC_BASE_URL", "").rstrip("/")
    if base.startswith("https://"):
        ws = "wss://" + base[len("https://") :] + "/twilio/ws"
    else:
        ws = "wss://localhost:8000/twilio/ws"
    greeting = "Agentic Quant Operations online. Ask about market risk, momentum, portfolio exposure, or a ticker analysis."
    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<Response><Connect><ConversationRelay url="{html.escape(ws, quote=True)}" welcomeGreeting="{html.escape(greeting, quote=True)}" ttsProvider="Google" voice="en-US-Wavenet-D" /></Connect></Response>"""
    return Response(content=xml, media_type="text/xml")


def _voice_answer(text: str) -> str:
    stop = {
        "A", "AN", "AND", "ARE", "AT", "FOR", "FROM", "HOW", "IN", "IS", "IT", "ME", "OF", "ON", "OR", "THE",
        "TO", "WHAT", "WHEN", "WITH", "SHOW", "TELL", "ABOUT", "RISK", "RISKS", "PRICE", "MARKET", "STOCK", "STOCKS",
        "ANALYZE", "ANALYSIS", "CHECK", "LOOK", "PLEASE", "SPYDER", "TICKER", "TICKERS", "PORTFOLIO", "MOMENTUM",
    }
    symbols = []
    for token in re.findall(r"\b[A-Z][A-Z.-]{0,5}\b", text.upper()):
        clean = token.strip(".-")
        if 1 <= len(clean) <= 5 and clean.isalpha() and clean not in stop and clean not in symbols:
            symbols.append(clean)
    if not symbols:
        symbols = ["SPY", "QQQ"]
    result = run_research_network(symbols[:3], 120)
    market = result["steps"][0]["output"]
    parts = []
    for symbol, row in list(market.items())[:3]:
        parts.append(f"{symbol} is {row['verdict']} at {row['close']}, RSI {row['rsi_14']}, Sharpe {row['sharpe']}")
    return ". ".join(parts) + ". This is analysis, not financial advice. Use position limits and validate with current market data."


@app.websocket("/twilio/ws")
async def twilio_ws(websocket: WebSocket) -> None:
    await websocket.accept()
    history: list[dict[str, str]] = []
    try:
        while True:
            event = await websocket.receive_json()
            etype = event.get("type")
            if etype == "prompt":
                prompt = event.get("voicePrompt") or event.get("text") or ""
                system = "You are a concise voice-first trading risk assistant. Answer in under 55 words, spoken style, never promise returns."
                llm = complete(system, "Caller said: " + prompt, max_tokens=180)
                answer = llm.text or _voice_answer(prompt)
                await websocket.send_json({"type": "text", "token": answer, "last": True})
            elif etype == "setup":
                await websocket.send_json({"type": "text", "token": "", "last": True})
    except WebSocketDisconnect:
        return
    except Exception:
        try:
            await websocket.send_json({"type": "text", "token": "I hit a temporary analysis error. Please repeat the ticker or risk question.", "last": True})
        except Exception:
            pass


for name, directory in [("nebius-static", ROOT / "apps" / "nebius"), ("agentic-static", ROOT / "apps" / "agentic-web"), ("cloud9-static", ROOT / "apps" / "cloud9")]:
    if directory.exists():
        app.mount(f"/static/{name}", StaticFiles(directory=directory), name=name)


# --- Open Agentic Web inference router -------------------------------------------------
# The browser runtime speaks OpenAI-compatible streaming chat completions. This endpoint
# keeps provider keys server-side for the site's default path. If no provider is configured,
# it emits a deterministic mock stream so the public network remains inspectable offline.
import json
import re
from fastapi import Request
from fastapi.responses import StreamingResponse


def _configured_upstreams() -> list[dict[str, str]]:
    providers = [
        ("NEBIUS_API_KEY", os.getenv("NEBIUS_BASE_URL", "https://api.tokenfactory.nebius.com/v1/"), os.getenv("NEBIUS_MODEL", "moonshotai/Kimi-K2.5")),
        ("OPENAI_API_KEY", os.getenv("TRANSWARP_TOKENHUB_BASE_URL", "https://console.transwarp-cloud.com/tokenhub/v1"), os.getenv("TRANSWARP_MODEL", "GLM-5.3-Flash")),
        ("openAI2_API_KEY", os.getenv("OMNIAKEY_BASE_URL", "https://api.omniakey.com/v1"), os.getenv("OMNIAKEY_MODEL", "gemini-3.8-flash")),
    ]
    configured = []
    for key_name, base, model in providers:
        key = os.getenv(key_name)
        if key:
            configured.append({"key": key, "base": base.rstrip("/"), "model": model})
    return configured


def _sse(payload: dict) -> str:
    return "data: " + json.dumps(payload, separators=(",", ":")) + "\n\n"


def _mock_completion_chunks(body: dict):
    messages = body.get("messages") or []
    tools = body.get("tools") or []
    called = {m.get("name") for m in messages if m.get("role") == "tool" and m.get("name")}
    available = [t.get("function", {}) for t in tools if t.get("function", {}).get("name")]
    next_tool = next((fn for fn in available if fn.get("name") not in called), None)
    last_user = next((m for m in reversed(messages) if m.get("role") == "user"), {})
    text = str(last_user.get("content") or "")
    chunk_id = "chatcmpl-quantops-mock"
    model = "quantops-deterministic-router"
    if next_tool:
        name = next_tool.get("name")
        schema = next_tool.get("parameters") or {}
        args: dict = {}
        if "symbols" in (schema.get("properties") or {}):
            candidates = re.findall(r"\b[A-Z]{1,6}(?:-[A-Z]{3})?\b", text.upper())
            stop = {"AND", "THE", "WITH", "WHAT", "EXPLAIN", "ANALYZE", "UPDATE", "SAVE", "CURRENT", "RISK"}
            symbols = [s for s in candidates if s not in stop][:8] or ["SPY", "QQQ", "AAPL"]
            args["symbols"] = symbols
        if "name" in (schema.get("properties") or {}):
            match = re.search(r"(?:called|named|as)\s+([A-Za-z0-9 _-]{2,60})", text, re.I)
            args["name"] = (match.group(1).strip() if match else "untitled scenario")[:60]
        for req in schema.get("required") or []:
            args.setdefault(req, text[:500] if (schema.get("properties") or {}).get(req, {}).get("type") == "string" else None)
        args = {k: v for k, v in args.items() if v is not None}
        delta = {"tool_calls": [{"index": 0, "id": "call_" + name, "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}]}
        yield _sse({"id": chunk_id, "object": "chat.completion.chunk", "model": model, "choices": [{"index": 0, "delta": delta, "finish_reason": None}]})
        yield _sse({"id": chunk_id, "object": "chat.completion.chunk", "model": model, "choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}]})
        yield "data: [DONE]\n\n"
        return
    tool_results = [str(m.get("content") or "") for m in messages if m.get("role") == "tool"]
    content = "I do not have grounded tool output for that yet."
    if tool_results:
        latest = tool_results[-1]
        try:
            parsed = json.loads(latest)
            if isinstance(parsed, dict) and parsed.get("assets"):
                assets = parsed.get("assets", [])
                content = "Grounded quantitative result: " + "; ".join(
                    f"{a.get('symbol')} is {a.get('verdict')} with Sharpe {a.get('sharpe')} and RSI {a.get('rsi14')}" for a in assets[:4]
                ) + f". Portfolio risk score is {parsed.get('portfolioRiskScore')}/100. This is educational research, not financial advice."
            elif isinstance(parsed, dict) and parsed.get("ok") is False:
                content = "The site action refused the request: " + str(parsed.get("reason"))
            elif isinstance(parsed, dict):
                content = "The grounded site action completed. Key result: " + json.dumps(parsed)[:900]
        except Exception:
            content = "Based on the grounded tool output: " + latest[:900]
    for part in [content[i : i + 90] for i in range(0, len(content), 90)]:
        yield _sse({"id": chunk_id, "object": "chat.completion.chunk", "model": model, "choices": [{"index": 0, "delta": {"content": part}, "finish_reason": None}]})
    yield _sse({"id": chunk_id, "object": "chat.completion.chunk", "model": model, "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]})
    yield "data: [DONE]\n\n"


async def _proxy_or_mock_stream(body: dict):
    upstreams = _configured_upstreams()
    if not upstreams:
        for chunk in _mock_completion_chunks(body):
            yield chunk
        return
    import httpx

    for upstream in upstreams:
        mapped = dict(body)
        if mapped.get("model") in {"quant-ops-default", "neuro-san-mock", ""}:
            mapped["model"] = upstream["model"]
        headers = {"Authorization": "Bearer " + upstream["key"], "Content-Type": "application/json"}
        try:
            async with httpx.AsyncClient(timeout=90) as client:
                async with client.stream("POST", upstream["base"] + "/chat/completions", headers=headers, json=mapped) as response:
                    if response.status_code >= 400:
                        continue
                    async for line in response.aiter_lines():
                        if line:
                            yield line + "\n\n"
                    return
        except Exception:
            continue
    for chunk in _mock_completion_chunks(body):
        yield chunk


@app.post("/api/llm/chat/completions")
@app.post("/agentic/api/llm/chat/completions")
async def agentic_llm(request: Request):
    body = await request.json()
    body["stream"] = True
    return StreamingResponse(_proxy_or_mock_stream(body), media_type="text/event-stream")


@app.get("/agentic/{path:path}")
def agentic_assets(path: str) -> FileResponse:
    safe = path.strip("/") or "index.html"
    if ".." in safe:
        return FileResponse(ROOT / "apps/agentic-web/index.html", status_code=404)
    return FileResponse(ROOT / "apps/agentic-web" / safe)


@app.get("/cloud9/{path:path}")
def cloud9_assets(path: str) -> FileResponse:
    safe = path.strip("/") or "index.html"
    if ".." in safe:
        return FileResponse(ROOT / "apps/cloud9/index.html", status_code=404)
    return FileResponse(ROOT / "apps/cloud9" / safe)
