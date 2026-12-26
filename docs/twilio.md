# Twilio Voice AI — QuantOps Riskline

QuantOps Riskline is a phone-first portfolio risk copilot built on Twilio Programmable Voice. It supports a trial-compatible speech `<Gather>` mode and an optional Conversation Relay mode after account upgrade. It is designed for traders, portfolio managers, treasury teams, and risk operators who need hands-free triage when markets are moving and opening a dashboard is too slow.

A caller can:

- analyze a ticker in natural language;
- speak a portfolio such as “forty percent SPY, thirty percent QQQ, twenty percent Nvidia, and ten percent cash”;
- receive weighted volatility, daily value at risk, drawdown, risk score, and concentration drivers;
- ask what happens if equities fall by a chosen percentage;
- receive a concrete mitigation sequence;
- ask for the latest risk action summary plus a detailed evidence report link by SMS;
- press `1` to repeat the last answer or press `9` to end; Conversation Relay mode additionally supports live interruption/reconnect.

## Why this is more than a standard support bot

The agent performs stateful quantitative work during the call. It keeps the caller's portfolio in session state, builds aligned daily return series, calculates covariance-based risk contributions, estimates beta-weighted shock impact, and uses those grounded calculations in the response. The LLM is used for concise natural-language synthesis when configured, while deterministic analytics keep the call functional and bounded-latency when a model provider is slow or unavailable.

## Twilio flow

1. Caller phones the Twilio number.
2. Twilio requests `POST /twilio/twiml`.
3. By default the service returns speech `<Gather>` TwiML so the demo works on a Twilio trial number.
4. Twilio transcribes the utterance and posts `SpeechResult`/`Digits` to `/twilio/gather`; the service keeps state by `CallSid`, runs the quantitative agent, and returns the next spoken gather.
5. Setting `TWILIO_VOICE_MODE=conversation-relay` switches `/twilio/twiml` to `<Connect><ConversationRelay>` and the websocket path for upgraded accounts.
6. If requested, the server sends the latest audit summary through the Twilio Messages API.
7. When `TWILIO_ENABLE_RECORDING=true` on an upgraded account, `<Start><Recording>` captures the call for demo/QA evidence and posts completion metadata to `/twilio/recording-status`; trial accounts sanitize recording verbs.
8. `/twilio/session-end` receives the end-of-session callback in Conversation Relay mode.

## Conversation Relay upgrade path

The optional relay-mode TwiML enables:

- `turnDetection="true"` for semantics-aware end-of-turn detection;
- `partialPrompts="true"` plus `includeInPrompt="turn-state"` so the server can ignore interim speech;
- `interruptible="any"` and `reportInputDuringAgentSpeech="any"` for natural barge-in;
- `interruptSensitivity="medium"` to balance responsiveness with false interruptions;
- `dtmfDetection="true"` for repeat/end controls;
- `applicationReconnect="true"` so Conversation Relay can reconnect and replay events after transient websocket drops;
- Deepgram `nova-3-general` transcription and Google `en-US-Wavenet-D` speech output.

## Quantitative methods

The voice layer uses the shared `aqo_core` analytics package:

- GitHub-refreshed daily market snapshot cache with bounded live-data fallback;
- weighted portfolio returns aligned across assets;
- annualized volatility, Sharpe ratio, max drawdown, and daily 95% / 99% historical value at risk;
- covariance-based percentage risk contributions;
- diversification benefit compared with weighted standalone volatility;
- beta-weighted first-order equity-shock stress estimates;
- deterministic synthetic fallback data for resilience when external market data is unavailable.

Stress-test outputs are explicitly labeled transparent scenario estimates, not predictions. All responses include risk or not-financial-advice guardrails and never promise returns.

## Required deployment settings

```bash
PUBLIC_BASE_URL=https://<public-host>
TWILIO_ACCOUNT_SID=<Twilio account SID>
TWILIO_AUTH_TOKEN=<Twilio auth token>
TWILIO_FROM_NUMBER=<Twilio phone number in E.164 format>
TWILIO_OUTBOUND_TOKEN=<judge access token for the hosted outbound-call trigger>
TWILIO_VOICE_MODE=gather # set conversation-relay after upgrading
TWILIO_ENABLE_RECORDING=false # set true after upgrading when recording is allowed
VOICE_LLM_POLISH=0 # optional bounded LLM phrasing; deterministic output remains the fallback
# Optional LLM polish providers; deterministic analytics still work without them
NEBIUS_API_KEY=<optional>
OPENAI_API_KEY=<optional Transwarp TokenHub key>
openAI2_API_KEY=<optional Omniakey key>
```

For trial setup, verify the account phone during signup/product trial onboarding, configure the trial number's custom inbound webhook to `POST https://<public-host>/twilio/twiml`, and use the verified account phone for recipient testing. The `/twilio/` page also exposes a token-protected, rate-limited outbound-call trigger for judge-provided phone numbers.

## Local validation

```bash
python -m compileall -q aqo_core api.py
PYTHONPATH=. pytest -q tests/test_voice.py
python -m uvicorn api:app --host 127.0.0.1 --port 8000
```

Then inspect:

- `GET /twilio/twiml` for valid speech `<Gather>` TwiML (or Conversation Relay TwiML when `TWILIO_VOICE_MODE=conversation-relay`);
- `POST /twilio/simulate` for the same deterministic agent logic without telephony side effects;
- `/twilio/` for the architecture dashboard and judge demo script.

## Demo script

1. “Analyze Nvidia.”
2. “My portfolio is forty percent SPY, thirty percent QQQ, twenty percent Nvidia, and ten percent cash.”
3. “What if the market drops five percent?”
4. Interrupt the answer, then say “Give me a mitigation plan.”
5. “Text me the summary.”
6. “Goodbye.”

## Responsible-use boundary

QuantOps Riskline provides quantitative analysis and scenario estimates for research and operational triage. It does not provide personalized financial advice, guaranteed outcomes, or execution instructions that cannot be independently validated.
