from __future__ import annotations

import asyncio
import html
import os
import time
import secrets
import threading
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from aqo_core.agents import run_nebius_copilot, run_research_network
from aqo_core.llm import complete, llm_status
from aqo_core.voice import answer_prompt, enhance_answer_with_llm
from aqo_core.zyrelyx import get_run, list_runs, mesh_manifest, mesh_metrics, mesh_selftest, run_autonomous_mesh, verify_run_audit

ROOT = Path(__file__).parent
app = FastAPI(title="Agentic Quant Operations", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


class AnalyzeRequest(BaseModel):
    symbols: list[str] = Field(default_factory=lambda: ["SPY", "QQQ", "AAPL"])
    days: int = 180


class NebiusCopilotRequest(BaseModel):
    symbols: list[str] = Field(default_factory=lambda: ["SPY", "QQQ", "NVDA"])
    weights: dict[str, float] | None = None
    days: int = 180
    market_shock: float = -0.05


class ZyrelyxRunRequest(BaseModel):
    objective: str = "Analyze SPY, QQQ and NVDA for a risk-controlled allocation."
    days: int = 180


ZYRELYX_RATE_BUCKETS: dict[str, list[float]] = {}
ZYRELYX_RATE_LOCK = threading.Lock()
ZYRELYX_RUN_SLOTS = threading.BoundedSemaphore(int(os.getenv("ZYRELYX_MAX_CONCURRENT_RUNS", "4")))


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "service": "agentic-quant-operations", "llm": llm_status()}


@app.post("/api/analyze")
def analyze(req: AnalyzeRequest) -> dict[str, Any]:
    return run_research_network(req.symbols, min(max(req.days, 60), 500))


@app.get("/api/analyze")
def analyze_get(symbols: str = "SPY,QQQ,AAPL", days: int = 180) -> dict[str, Any]:
    return run_research_network([s.strip() for s in symbols.split(",")], min(max(days, 60), 500))


@app.post("/api/nebius/copilot")
def nebius_copilot(req: NebiusCopilotRequest) -> dict[str, Any]:
    return run_nebius_copilot(req.symbols, req.weights, min(max(req.days, 60), 500), req.market_shock)


@app.get("/api/nebius/copilot")
def nebius_copilot_get(symbols: str = "SPY,QQQ,NVDA", days: int = 180, market_shock: float = -0.05) -> dict[str, Any]:
    return run_nebius_copilot([s.strip() for s in symbols.split(",")], None, min(max(days, 60), 500), market_shock)


@app.post("/api/zyrelyx/run")
def zyrelyx_run(req: ZyrelyxRunRequest, request: Request) -> Any:
    forwarded = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    client = forwarded or (request.client.host if request.client else "unknown")
    now = time.time()
    limit = int(os.getenv("ZYRELYX_RATE_LIMIT_PER_MINUTE", "12"))
    with ZYRELYX_RATE_LOCK:
        bucket = [ts for ts in ZYRELYX_RATE_BUCKETS.get(client, []) if now - ts < 60]
        if len(bucket) >= limit:
            ZYRELYX_RATE_BUCKETS[client] = bucket
            retry_after = max(1, int(60 - (now - bucket[0]))) if bucket else 60
        else:
            retry_after = 0
            bucket.append(now)
            ZYRELYX_RATE_BUCKETS[client] = bucket
            if len(ZYRELYX_RATE_BUCKETS) > 500:
                ZYRELYX_RATE_BUCKETS.pop(next(iter(ZYRELYX_RATE_BUCKETS)))
    if retry_after:
        return JSONResponse(status_code=429, content={"ok": False, "error": "rate-limited", "retry_after_seconds": retry_after})
    if not ZYRELYX_RUN_SLOTS.acquire(blocking=False):
        return JSONResponse(status_code=429, content={"ok": False, "error": "mesh-capacity-busy", "retry_after_seconds": 5})
    try:
        return run_autonomous_mesh(req.objective, min(max(req.days, 60), 500))
    finally:
        ZYRELYX_RUN_SLOTS.release()


@app.get("/api/zyrelyx/metrics")
def zyrelyx_metrics() -> dict[str, Any]:
    return mesh_metrics()


@app.get("/api/zyrelyx/manifest")
def zyrelyx_manifest() -> dict[str, Any]:
    return mesh_manifest()


@app.get("/api/zyrelyx/selftest")
def zyrelyx_selftest() -> dict[str, Any]:
    return mesh_selftest()


@app.get("/api/zyrelyx/runs")
def zyrelyx_runs() -> list[dict[str, Any]]:
    return list_runs()


@app.get("/api/zyrelyx/runs/{run_id}")
def zyrelyx_run_detail(run_id: str) -> Any:
    row = get_run(run_id)
    if not row:
        return JSONResponse(status_code=404, content={"ok": False, "error": "run-not-found"})
    return row


@app.get("/api/zyrelyx/runs/{run_id}/verify")
def zyrelyx_run_verify(run_id: str) -> Any:
    row = get_run(run_id)
    if not row:
        return JSONResponse(status_code=404, content={"ok": False, "error": "run-not-found"})
    return verify_run_audit(row)


def _static_page(path: str) -> FileResponse:
    return FileResponse(ROOT / path)


@app.get("/", response_class=HTMLResponse)
def home() -> HTMLResponse:
    return HTMLResponse(
        """
        <html><head><title>Agentic Quant Operations</title><meta name='viewport' content='width=device-width,initial-scale=1'><style>body{font-family:Inter,system-ui;background:#07111f;color:white;margin:0;display:grid;place-items:center;min-height:100vh}a{color:#69d2ff}.card{max-width:760px;padding:42px;border:1px solid #24405e;border-radius:24px;background:#0c1b2d;box-shadow:0 20px 80px #0008}</style></head>
        <body><main class='card'><h1>Agentic Quant Operations</h1><p>One shared quantitative-agent core powering five hackathon experiences.</p><ul><li><a href='/nebius/'>Nebius research copilot</a></li><li><a href='/agentic/'>Open agentic web network</a></li><li><a href='/cloud9/'>Cloud9 Clutch Control mini-game</a></li><li><a href='/zyrelyx/'>Zyrelyx autonomous operations mesh</a></li><li><a href='/docs'>API documentation</a></li></ul></main></body></html>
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


@app.get("/zyrelyx/")
def zyrelyx() -> FileResponse:
    return _static_page("apps/zyrelyx/index.html")


@app.get("/agent-network.json")
def agent_network() -> FileResponse:
    return _static_page("apps/agentic-web/agent-network.json")


@app.get("/.well-known/agent-network.json")
def agent_network_well_known() -> FileResponse:
    return _static_page("apps/agentic-web/agent-network.json")


# Twilio Conversation Relay entrypoint. Set PUBLIC_BASE_URL to the deployed HTTPS origin.
VOICE_SESSIONS: dict[str, dict[str, Any]] = {}
VOICE_RECORDINGS: list[dict[str, Any]] = []
VOICE_REPORTS: dict[str, dict[str, Any]] = {}
OUTBOUND_RATE: dict[str, list[float]] = {}
OUTBOUND_DAILY: list[float] = []
VOICE_METRICS: dict[str, Any] = {
    "sessions": 0,
    "reconnects": 0,
    "prompts": 0,
    "interruptions": 0,
    "sms_sent": 0,
    "llm_polished": 0,
    "errors": 0,
    "started_at": int(time.time()),
}


async def _form_data(request: Request) -> dict[str, str]:
    raw = (await request.body()).decode("utf-8", "replace")
    return {key: values[-1] for key, values in parse_qs(raw, keep_blank_values=True).items()}


def _public_base(request: Request | None = None) -> str:
    base = os.getenv("PUBLIC_BASE_URL", "").rstrip("/")
    if base:
        return base
    return str(request.base_url).rstrip("/") if request else ""


def _say_voice() -> str:
    return html.escape(os.getenv("TWILIO_TTS_VOICE", "Polly.Joanna"), quote=True)


def _gather_response(prompt: str, base: str, start_recording: bool = False) -> Response:
    action = html.escape(base + "/twilio/gather" if base else "/twilio/gather", quote=True)
    voice = _say_voice()
    hints = html.escape("Nvidia,Apple,Microsoft,SPY,QQQ,portfolio,volatility,value at risk,stress test,market shock,mitigation,treasury,gold,cash", quote=True)
    recording_xml = ""
    if start_recording and base.startswith("https://") and os.getenv("TWILIO_ENABLE_RECORDING", "").lower() in {"1", "true", "yes"}:
        callback = html.escape(base + "/twilio/recording-status", quote=True)
        recording_xml = f'<Start><Recording recordingStatusCallback="{callback}" recordingStatusCallbackEvent="completed" /></Start>'
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<Response>{recording_xml}<Gather input="speech dtmf" action="{action}" method="POST" language="en-US" '
        f'hints="{hints}" timeout="6" speechTimeout="3" enhanced="true">'
        f'<Say voice="{voice}">{html.escape(prompt)}</Say></Gather>'
        f'<Say voice="{voice}">I did not hear a response. Ending the Riskline demo now.</Say><Hangup/>'
        '</Response>'
    )
    return Response(content=xml, media_type="text/xml")


def _end_response(prompt: str) -> Response:
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<Response><Say voice="{_say_voice()}">{html.escape(prompt)}</Say><Hangup/></Response>'
    )
    return Response(content=xml, media_type="text/xml")


@app.api_route("/twilio/twiml", methods=["GET", "POST"])
def twiml(request: Request) -> Response:
    base = _public_base(request)
    greeting = (
        "QuantOps Riskline online. Give me a ticker, portfolio percentages, or a market shock stress test. Press 1 to repeat the last answer or 9 to finish."
    )
    if os.getenv("TWILIO_VOICE_MODE", "gather") != "conversation-relay":
        return _gather_response(greeting, base, start_recording=True)
    if base.startswith("https://"):
        ws = "wss://" + base[len("https://") :] + "/twilio/ws"
        action = base + "/twilio/session-end"
    else:
        ws = "wss://localhost:8000/twilio/ws"
        action = ""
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
    recording_xml = f'<Start><Recording recordingStatusCallback="{html.escape(base + "/twilio/recording-status", quote=True)}" recordingStatusCallbackEvent="completed" /></Start>' if base.startswith("https://") and os.getenv("TWILIO_ENABLE_RECORDING", "").lower() in {"1", "true", "yes"} else ""
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<Response>{recording_xml}<Connect{action_attr}><ConversationRelay {attr_text}>'
        '<Parameter name="surface" value="quantops-riskline" />'
        '</ConversationRelay></Connect></Response>'
    )
    return Response(content=xml, media_type="text/xml")


@app.api_route("/twilio/gather", methods=["POST"])
async def twilio_gather(request: Request) -> Response:
    form = await _form_data(request)
    call_sid = str(form.get("CallSid") or secrets.token_hex(8))
    direction = str(form.get("Direction") or "")
    caller = str(form.get("To") or "") if direction.startswith("outbound") else str(form.get("From") or "")
    state = VOICE_SESSIONS.setdefault(
        call_sid,
        {
            "generation": 0,
            "created_at": time.time(),
            "session_id": call_sid,
            "from": str(form.get("From") or ""),
            "to": str(form.get("To") or ""),
            "caller": caller,
            "call_sid": call_sid,
        },
    )
    if "gather_started" not in state:
        state["gather_started"] = True
        VOICE_METRICS["sessions"] += 1
    digits = str(form.get("Digits") or "")
    if digits == "9":
        return _end_response("Riskline complete. Stay disciplined and validate before acting. Goodbye.")
    if digits == "1" and state.get("last_answer"):
        return _gather_response(str(state["last_answer"]), _public_base(request))
    prompt = str(form.get("SpeechResult") or "").strip()
    if not prompt:
        return _gather_response("I did not catch that. Please repeat the ticker, portfolio, or stress-test request.", _public_base(request))
    VOICE_METRICS["prompts"] += 1
    started = time.time()
    result = await asyncio.to_thread(answer_prompt, prompt, state)
    state["last_kind"] = str(result.get("kind") or "unknown")
    answer = str(result.get("text") or "I could not analyze that request.")
    llm_budget = 4.2 - (time.time() - started)
    if result.get("llm_eligible") and llm_budget > 0.7 and os.getenv("VOICE_LLM_POLISH", "0") == "1":
        try:
            polished = await asyncio.wait_for(
                asyncio.to_thread(enhance_answer_with_llm, str(result.get("kind")), prompt, answer, result.get("analysis") or result.get("summary")),
                timeout=min(2.2, llm_budget),
            )
            if polished and polished != answer:
                answer = polished
                VOICE_METRICS["llm_polished"] += 1
        except Exception:
            pass
    if result.get("sms"):
        caller = state.get("caller") or state.get("from")
        sms_body = str(result["sms"])
        base = _public_base(request)
        if base.startswith("https://"):
            report_id = _create_voice_report(state, sms_body)
            state["last_report_id"] = report_id
            sms_body += " Detailed report: " + base + "/twilio/report/" + report_id
        if caller:
            sent, _ = await asyncio.to_thread(send_twilio_sms, caller, sms_body)
            if sent:
                VOICE_METRICS["sms_sent"] += 1
            else:
                answer = "I prepared the risk summary, but SMS delivery is unavailable right now. The analysis is still valid, and you can ask me to repeat it."
    if result.get("end"):
        return _end_response(answer)
    return _gather_response(answer + " What would you like next?", _public_base(request))


@app.api_route("/twilio/recording-status", methods=["POST"])
async def twilio_recording_status(request: Request) -> Response:
    form = await _form_data(request)
    row = {
        "recording_sid": str(form.get("RecordingSid") or ""),
        "recording_url": str(form.get("RecordingUrl") or ""),
        "call_sid": str(form.get("CallSid") or ""),
        "status": str(form.get("RecordingStatus") or ""),
        "duration": str(form.get("RecordingDuration") or ""),
        "received_at": int(time.time()),
    }
    if row["recording_sid"]:
        VOICE_RECORDINGS.append(row)
        del VOICE_RECORDINGS[:-10]
    return Response(status_code=204)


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


def _twilio_rest_config() -> tuple[str, str, str] | None:
    account_sid = os.getenv("TWILIO_ACCOUNT_SID")
    api_key_sid = os.getenv("TWILIO_API_KEY_SID")
    api_secret = os.getenv("TWILIO_API_KEY_SECRET") or os.getenv("TWILIO_AUTH_TOKEN")
    if not account_sid or not api_secret:
        return None
    return account_sid, api_key_sid or account_sid, api_secret


def send_twilio_sms(to: str, body: str) -> tuple[bool, str]:
    config = _twilio_rest_config()
    sender = os.getenv("TWILIO_FROM_NUMBER")
    if not config or not sender:
        return False, "Twilio messaging environment is not configured"
    sid, auth_user, auth_secret = config
    try:
        import httpx

        response = httpx.post(
            f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json",
            auth=(auth_user, auth_secret),
            data={"From": sender, "To": to, "Body": body[:1500]},
            timeout=10,
        )
        if response.status_code < 300:
            return True, "sent"
        return False, f"Twilio API returned {response.status_code}"
    except Exception as exc:
        return False, str(exc)[:120]


def create_twilio_outbound_call(to_number: str, base_url: str) -> tuple[bool, str]:
    config = _twilio_rest_config()
    from_number = os.getenv("TWILIO_FROM_NUMBER")
    if not config or not from_number:
        return False, "twilio-not-configured"
    sid, auth_user, auth_secret = config
    try:
        import httpx

        response = httpx.post(
            f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Calls.json",
            auth=(auth_user, auth_secret),
            data={
                "To": to_number,
                "From": from_number,
                "Url": base_url.rstrip("/") + "/twilio/twiml",
                "Method": "POST",
            },
            timeout=12,
        )
        if 200 <= response.status_code < 300:
            return True, str(response.json().get("sid", "created"))
        return False, f"twilio-status-{response.status_code}"
    except Exception as exc:
        return False, str(exc)[:120]


def _redact_phone(value: str | None) -> str:
    if not value:
        return ""
    return "***" + value[-4:]


def _create_voice_report(state: dict[str, Any], summary: str) -> str:
    report_id = secrets.token_urlsafe(8)
    VOICE_REPORTS[report_id] = {
        "created_at": int(time.time()),
        "summary": summary,
        "portfolio": state.get("portfolio") or {},
        "analysis": state.get("last_analysis") or {},
    }
    while len(VOICE_REPORTS) > 100:
        VOICE_REPORTS.pop(next(iter(VOICE_REPORTS)))
    return report_id


def _json_pretty(value: Any) -> str:
    import json as local_json

    return html.escape(local_json.dumps(value, indent=2, default=str)[:12000])


async def _process_voice_prompt(websocket: WebSocket, state: dict[str, Any], prompt: str) -> None:
    generation = int(state.get("generation", 0))
    result = await asyncio.to_thread(answer_prompt, prompt, state)
    if generation != int(state.get("generation", 0)):
        return
    answer = str(result.get("text") or "I could not analyze that request.")
    if result.get("llm_eligible") and os.getenv("VOICE_LLM_POLISH", "0") == "1":
        try:
            polished = await asyncio.wait_for(
                asyncio.to_thread(enhance_answer_with_llm, str(result.get("kind")), prompt, answer, result.get("analysis") or result.get("summary")),
                timeout=3,
            )
            if polished:
                answer = polished
        except Exception:
            pass
    if result.get("sms"):
        caller = state.get("caller") or state.get("from")
        sms_body = str(result["sms"])
        base = os.getenv("PUBLIC_BASE_URL", "").rstrip("/")
        if base.startswith("https://"):
            report_id = _create_voice_report(state, sms_body)
            state["last_report_id"] = report_id
            sms_body += " Detailed report: " + base + "/twilio/report/" + report_id
        if caller:
            sent, detail = await asyncio.to_thread(send_twilio_sms, caller, sms_body)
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


@app.post("/twilio/outbound-call")
async def twilio_outbound_call(request: Request) -> dict[str, Any]:
    form = await _form_data(request)
    expected_token = os.getenv("TWILIO_OUTBOUND_TOKEN", "")
    provided_token = str(form.get("token") or "")
    if not expected_token or not secrets.compare_digest(provided_token, expected_token):
        return {"ok": False, "error": "invalid-trigger-token"}
    to_number = str(form.get("to") or "").strip()
    if not re.fullmatch(r"\+\d{8,15}", to_number):
        return {"ok": False, "error": "use-e164-phone-number"}
    now = time.time()
    forwarded = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    client = forwarded or (request.client.host if request.client else "unknown")
    attempts = [ts for ts in OUTBOUND_RATE.get(client, []) if now - ts < 3600]
    daily = [ts for ts in OUTBOUND_DAILY if now - ts < 86400]
    OUTBOUND_DAILY[:] = daily
    if len(attempts) >= 5:
        return {"ok": False, "error": "rate-limited-try-later"}
    if len(daily) >= 30:
        return {"ok": False, "error": "demo-daily-limit-reached"}
    attempts.append(now)
    daily.append(now)
    OUTBOUND_RATE[client] = attempts
    OUTBOUND_DAILY[:] = daily
    base = os.getenv("PUBLIC_BASE_URL", "").rstrip("/") or str(request.base_url).rstrip("/")
    sent, detail = await asyncio.to_thread(create_twilio_outbound_call, to_number, base)
    if sent:
        VOICE_METRICS["outbound_calls"] = int(VOICE_METRICS.get("outbound_calls", 0)) + 1
    return {"ok": sent, "detail": detail}


@app.get("/twilio/report/{report_id}", response_class=HTMLResponse)
def twilio_report(report_id: str) -> HTMLResponse:
    report = VOICE_REPORTS.get(report_id)
    if not report:
        return HTMLResponse("<h1>Report expired</h1><p>Riskline demo reports are ephemeral. Start a new call to generate a fresh report.</p>", status_code=404)
    created = time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime(report["created_at"]))
    portfolio = html.escape(", ".join(f"{k}: {v}%" for k, v in (report.get("portfolio") or {}).items()) or "Ticker-only analysis")
    body = f"""<!doctype html><html><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>QuantOps Riskline report</title><style>body{{font-family:Inter,system-ui;background:#07111f;color:#eef6ff;margin:0;padding:28px}}main{{max-width:900px;margin:auto}}.card{{background:#0c1b2d;border:1px solid #294a68;border-radius:18px;padding:22px;margin:16px 0}}pre{{white-space:pre-wrap;background:#06111f;border-radius:12px;padding:14px;color:#cfe6f9}}p,td{{color:#9db2c9}}h1,h2{{margin-top:0}}</style></head><body><main><h1>QuantOps Riskline report</h1><p>Generated {html.escape(created)} during a live Twilio voice session.</p><div class='card'><h2>Spoken audit summary</h2><p>{html.escape(report.get('summary',''))}</p></div><div class='card'><h2>Portfolio input</h2><p>{portfolio}</p></div><div class='card'><h2>Quantitative evidence</h2><pre>{_json_pretty(report.get('analysis'))}</pre></div><p>This report contains transparent scenario estimates and quantitative research evidence, not personalized financial advice or return guarantees.</p></main></body></html>"""
    return HTMLResponse(body)


@app.get("/twilio/ops")
def twilio_ops() -> dict[str, Any]:
    sessions = []
    for session_id, state in list(VOICE_SESSIONS.items())[-20:]:
        sessions.append(
            {
                "session_id": session_id[-8:] if session_id else "",
                "caller": _redact_phone(state.get("from")),
                "portfolio_symbols": sorted((state.get("portfolio") or {}).keys()),
                "last_kind": state.get("last_kind"),
                "age_seconds": int(time.time() - float(state.get("created_at", time.time()))),
            }
        )
    return {"metrics": VOICE_METRICS, "recent_sessions": sessions, "recordings": VOICE_RECORDINGS[-5:]}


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
from fastapi.responses import StreamingResponse


def _configured_upstreams() -> list[dict[str, str]]:
    providers = [
        ("NEBIUS_API_KEY", os.getenv("NEBIUS_BASE_URL", "https://api.tokenfactory.nebius.com/v1/"), os.getenv("NEBIUS_MODEL", "nvidia/Nemotron-3.5-Super-VL")),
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
