# Twilio Voice AI — QuantOps Voice Risk Assistant

The Twilio surface turns the shared quantitative core into a real-time voice-first market and portfolio-risk assistant using Twilio Conversation Relay.

## Flow

1. Caller phones the Twilio number.
2. Twilio requests `/twilio/twiml`.
3. The service returns Conversation Relay TwiML pointing at `/twilio/ws`.
4. Conversation Relay handles speech-to-text, interruption, and text-to-speech.
5. The FastAPI websocket routes the caller's prompt to deterministic quantitative analysis or configured LLM inference.
6. Short spoken answers are streamed back.

## Required deployment settings

```bash
PUBLIC_BASE_URL=https://<public-host>
NEBIUS_API_KEY=<optional>
OPENAI_API_KEY=<optional Transwarp TokenHub key>
```

Configure the Twilio voice webhook for the phone number to `POST /twilio/twiml`.

## Voice design

- answers are concise and spoken-style
- no guaranteed-return claims
- explicit “not financial advice” guardrail
- deterministic fallback when LLM inference is unavailable
- ticker extraction and portfolio-risk explanations grounded in the shared analytics engine
