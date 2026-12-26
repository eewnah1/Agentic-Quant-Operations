from __future__ import annotations

import asyncio
import html
import os
import time
from pathlib import Path
from typing import Any

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from aqo_core.agents import run_research_network
from aqo_core.llm import complete, llm_status
from aqo_core.voice import answer_prompt, enhance_answer_with_llm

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
VOICE_SESSIONS: dict[str, dict[str, Any]] = {}
VOICE_METRICS: dict[str, Any] = {
    "sessions": 0,
    "reconnects": 0,
    "prompts": 0,
    "interruptions": 0,
    "sms_sent": 0,
    "errors": 0,
    "started_at": int(time.time()),
}


@app.api_route("/twilio/twiml", methods=["GET", "POST"])
def twiml() -> Response:
    base = os.getenv("PUBLIC_BASE_URL", "").rstrip("/")
    if base.startswith("https://"):
        ws = "wss://" + base[len("https://") :] + "/twilio/ws"
        action = base + "/twilio/session-end"
    else:
        ws = "wss://localhost:8000/twilio/ws"
        action = ""
    greeting = (
        "QuantOps Riskline online. I can analyze a ticker, lock in your portfolio, run a market shock stress test, "
        "and text you the mitigation summary. What position or portfolio should I triage first?"
    )
    attrs = {
        "url": ws,
        "welcomeGreeting": greeting,
        "welcomeGreetingInterruptible": "speech",
        "language": "en-US",
        "ttsProvider": "Google",
        "voice": "en-US-Wavenet-D",
        "transcriptionProvider": "Deepgram",
        "speechModel": "nova-3-general",
        "turnDetection": "true",
        "includeInPrompt": "turn-state",
        "partialPrompts": "true",
        "interruptible": "any",
        "interruptSensitivity": "medium",
        "reportInputDuringAgentSpeech": "any",
        "dtmfDetection": "true",
        "speechTimeout": "auto",
        "applicationReconnect": "true",
    }
    attr_text = " ".join(f'{key}="{html.escape(str(value), quote=True)}"' for key, value in attrs.items())
    action_attr = f' action="{html.escape(action, quote=True)}" method="POST"' if action else ""
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<Response><Connect{action_attr}><ConversationRelay {attr_text}>'
        '<Parameter name="surface" value="quantops-riskline" />'
        '</ConversationRelay></Connect></Response>'
    )
    return Response(content=xml, media_type="text/xml")


@app.api_route("/twilio/session-end", methods=["GET", "POST"])
def twilio_session_end() -> Response:
    return Response(content='<?xml version="1.0" encoding="UTF-8"?><Response></Response>', media_type="text/xml")


def _voice_chunks(text: str) -> list[str]:
    sentences: list[str] = []
    start_index = 0
    for index, char in enumerate(text):
        if char not in ".!?":
            continue
        previous_char = text[index - 1] if index else ""
        next_char = text[index + 1] if index + 1 < len(text) else ""
        if char == "." and previous_char.isdigit() and next_char.isdigit():
            continue
        if next_char and not next_char.isspace():
            continue
        part = text[start_index : index + 1].strip()
        if part:
            sentences.append(part)
        start_index = index + 1
    tail = text[start_index:].strip()
    if tail:
        sentences.append(tail)
    chunks: list[str] = []
    for sentence in sentences:
        if len(sentence) <= 180:
            chunks.append(sentence + " ")
        else:
            pieces = [piece.strip() for piece in sentence.split(",") if piece.strip()]
            current = ""
            for piece in pieces:
                candidate = (current + ", " + piece).strip(", ")
                if len(candidate) > 160 and current:
                    chunks.append(current + ". ")
                    current = piece
                else:
                    current = candidate
            if current:
                chunks.append(current + ". ")
    return chunks or ["I could not produce a response. "]


async def _send_voice(websocket: WebSocket, text: str) -> None:
    chunks = _voice_chunks(text)
    for index, chunk in enumerate(chunks):
        await websocket.send_json(
            {
                "type": "text",
                "token": chunk,
                "last": index == len(chunks) - 1,
                "interruptible": True,
                "preemptible": True,
            }
        )


def send_twilio_sms(to: str, body: str) -> tuple[bool, str]:
    sid = os.getenv("TWILIO_ACCOUNT_SID")
    token = os.getenv("TWILIO_AUTH_TOKEN")
    sender = os.getenv("TWILIO_FROM_NUMBER")
    if not sid or not token or not sender:
        return False, "Twilio messaging environment is not configured"
    try:
        import httpx

        response = httpx.post(
            f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json",
            auth=(sid, token),
            data={"From": sender, "To": to, "Body": body[:1500]},
            timeout=10,
        )
        if response.status_code < 300:
            return True, "sent"
        return False, f"Twilio API returned {response.status_code}"
    except Exception as exc:
        return False, str(exc)[:120]


def _redact_phone(value: str | None) -> str:
    if not value:
        return ""
    return "***" + value[-4:]


async def _process_voice_prompt(websocket: WebSocket, state: dict[str, Any], prompt: str) -> None:
    generation = int(state.get("generation", 0))
    result = await asyncio.to_thread(answer_prompt, prompt, state)
    if generation != int(state.get("generation", 0)):
        return
    answer = str(result.get("text") or "I could not analyze that request.")
    if result.get("llm_eligible") and os.getenv("VOICE_LLM_POLISH", "1") != "0":
        try:
            polished = await asyncio.wait_for(
                asyncio.to_thread(enhance_answer_with_llm, str(result.get("kind")), prompt, answer, result.get("analysis") or result.get("summary")),
                timeout=8,
            )
            if polished:
                answer = polished
        except Exception:
            pass
    if result.get("sms"):
        caller = state.get("from")
        if caller:
            sent, detail = await asyncio.to_thread(send_twilio_sms, caller, str(result["sms"]))
            if sent:
                VOICE_METRICS["sms_sent"] += 1
            else:
                answer = "I prepared the risk summary, but SMS delivery is unavailable right now. The analysis is still valid, and you can ask me to repeat it."
    if generation != int(state.get("generation", 0)):
        return
    await _send_voice(websocket, answer)
    if result.get("end"):
        await asyncio.sleep(min(9, max(3, len(answer) / 16)))
        try:
            await websocket.send_json({"type": "end", "handoffData": '{"reasonCode":"caller-complete","reason":"caller ended riskline session"}'})
        except Exception:
            pass


@app.websocket("/twilio/ws")
async def twilio_ws(websocket: WebSocket) -> None:
    await websocket.accept()
    state: dict[str, Any] = {"generation": 0, "created_at": time.time()}
    tasks: set[asyncio.Task] = set()
    try:
        while True:
            event = await websocket.receive_json()
            etype = event.get("type")
            if etype == "setup":
                session_id = str(event.get("sessionId") or "")
                if session_id and session_id in VOICE_SESSIONS:
                    state = VOICE_SESSIONS[session_id]
                    state["generation"] = int(state.get("generation", 0)) + 1
                    VOICE_METRICS["reconnects"] += 1
                else:
                    state = {
                        "generation": 0,
                        "created_at": time.time(),
                        "session_id": session_id,
                        "from": event.get("from"),
                        "to": event.get("to"),
                        "call_sid": event.get("callSid"),
                    }
                    if session_id:
                        VOICE_SESSIONS[session_id] = state
                    VOICE_METRICS["sessions"] += 1
            elif etype == "prompt":
                if not event.get("last", True):
                    continue
                prompt = event.get("voicePrompt") or event.get("text") or ""
                if not prompt.strip():
                    continue
                state["generation"] = int(state.get("generation", 0)) + 1
                VOICE_METRICS["prompts"] += 1
                task = asyncio.create_task(_process_voice_prompt(websocket, state, prompt))
                tasks.add(task)
                task.add_done_callback(tasks.discard)
            elif etype == "interrupt":
                state["generation"] = int(state.get("generation", 0)) + 1
                VOICE_METRICS["interruptions"] += 1
            elif etype == "dtmf":
                digit = str(event.get("digit") or "")
                if digit == "1" and state.get("last_answer"):
                    await _send_voice(websocket, str(state["last_answer"]))
                elif digit == "9":
                    await websocket.send_json({"type": "end", "handoffData": '{"reasonCode":"dtmf-end","reason":"caller pressed 9"}'})
            elif etype == "error":
                VOICE_METRICS["errors"] += 1
    except WebSocketDisconnect:
        return
    except Exception:
        VOICE_METRICS["errors"] += 1
        try:
            await _send_voice(websocket, "I hit a temporary analysis error. Please repeat the ticker, portfolio, or stress-test request.")
        except Exception:
            pass
    finally:
        for task in tasks:
            task.cancel()


class VoiceSimulationRequest(BaseModel):
    prompt: str
    portfolio: dict[str, float] | None = None


@app.post("/twilio/simulate")
def twilio_simulate(req: VoiceSimulationRequest) -> dict[str, Any]:
    state: dict[str, Any] = {"portfolio": req.portfolio or {}}
    result = answer_prompt(req.prompt, state)
    return {
        "kind": result.get("kind"),
        "text": result.get("text"),
        "summary": result.get("summary"),
        "portfolio": state.get("portfolio"),
        "note": "Text simulation of the same deterministic voice-agent logic; SMS and telephony side effects are disabled here.",
    }


@app.get("/twilio/ops")
def twilio_ops() -> dict[str, Any]:
    sessions = []
    for session_id, state in list(VOICE_SESSIONS.items())[-20:]:
        sessions.append(
            {
                "session_id": session_id[-8:] if session_id else "",
                "caller": _redact_phone(state.get("from")),
                "portfolio_symbols": sorted((state.get("portfolio") or {}).keys()),
                "age_seconds": int(time.time() - float(state.get("created_at", time.time()))),
            }
        )
    return {"metrics": VOICE_METRICS, "recent_sessions": sessions}


@app.get("/twilio/")
def twilio_app() -> FileResponse:
    return _static_page("apps/twilio/index.html")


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
