# Agentic Quant Operations

A unified, low-cost agentic quantitative-operations platform differentiated into six hackathon submissions. The design intentionally reuses one deterministic quantitative core while exposing each sponsor-required surface independently.

## Architecture

```text
┌────────────────────────────────────────────────────────────┐
│ Agentic Quant Operations monorepo                          │
├────────────────────────────────────────────────────────────┤
│ aqo_core                                                   │
│ ├─ market data loading with deterministic fallback         │
│ ├─ technical, risk, backtest and portfolio analytics       │
│ ├─ auditable multi-agent orchestration                     │
│ └─ OpenAI-compatible inference abstraction                 │
├────────────────────────────────────────────────────────────┤
│ apps/zyrelyx      Zyrelyx autonomous operations mesh       │
│ apps/nebius       Evidence-first Nebius portfolio copilot   │
│ apps/twilio       QuantOps Riskline voice risk copilot       │
│ apps/agentic-web  Browser-executable open agent network    │
│ apps/cloud9       Original esports event mini-game         │
│ apps/codegeist    Atlassian Forge/Rovo/MCP release copilot │
└────────────────────────────────────────────────────────────┘
```

Cost controls:

- one public monorepo and one shared backend instead of six separate platforms
- deterministic local analytics as the default path
- sponsor/free-credit LLM inference only where the rules require or reward it
- GitHub Actions for repeatable CI instead of repeated manual validation
- Transwarp compute/storage/inference can be used for heavier quantitative jobs without GPU spend here
- no child agents, duplicate deployments, paid market data, or always-on GPU requirements

## Quick start

```bash
pip install -r requirements.txt
uvicorn api:app --host 0.0.0.0 --port 8000
```

Live unified backend: https://agentic-quant-operations.onrender.com  
Dedicated Zyrelyx judge endpoint: https://zyrelyx-quantops-mesh.onrender.com

Open:

- `/zyrelyx/` — autonomous operations mesh
- `/nebius/` — quantitative research copilot
- `/agentic/` — open agentic web site through the unified backend
- `/cloud9/` — browser mini-game through the unified backend
- `/docs` — API schema
- `/twilio/` — QuantOps Riskline architecture and simulation dashboard
- `/twilio/twiml` — Twilio Conversation Relay entrypoint

Static Nebius mirror: https://eewnah1.github.io/Agentic-Quant-Operations/apps/nebius/ — primary hosted copilot: https://agentic-quant-operations.onrender.com/nebius/. Architecture and direct Token Factory details are in `docs/nebius.md`.

### Nebius Token Factory and NVIDIA model usage

The Nebius copilot uses Nebius Token Factory directly through the OpenAI-compatible endpoint `https://api.tokenfactory.nebius.com/v1/`, with `nvidia/Nemotron-3.5-Super-VL` as the default model. Token Factory accelerates the two reasoning-heavy stages: RiskCommittee structured risk analysis and ReportWriter investment-committee memo synthesis. Numerical evidence remains local and deterministic so the hosted model is used only where it adds the most value. Setup and validation instructions are in `docs/nebius.md`.

Static Zyrelyx mesh deployment: https://eewnah1.github.io/Agentic-Quant-Operations/apps/zyrelyx/ — public technical walkthrough: https://youtu.be/-HTyMUgZo0o. The nine-agent mesh includes concurrent market/backtest/risk/stress specialists, ReliabilityCritic guardrails, ReportWriter synthesis, an EvidenceLedger SHA-256 run fingerprint, counterfactual mitigation comparison, durable run memory, and runtime reliability metrics. The mirror tries the dedicated Render endpoint first, exposes `GET /api/zyrelyx/selftest` for judge-facing conformance evidence, and provides `GET /api/zyrelyx/runs/{run_id}/verify` plus `GET /api/zyrelyx/metrics` to independently recompute audit fingerprints and inspect reliability behavior. Architecture and test instructions are in `docs/zyrelyx.md`; the production scalability and guardrail operating model is in `docs/zyrelyx-production.md`; final judge-facing validation evidence is in `docs/zyrelyx-validation.md`.

Static Open Agentic Web deployment: https://eewnah1.github.io/Agentic-Quant-Operations/apps/agentic-web/ — official Stage 1 conformance result: PASS, with evidence in `docs/agentic-web-stage1-report.txt`. Its browser quantitative engine uses `apps/agentic-web/market-snapshot.json`, a public market-data snapshot refreshed by GitHub Actions, so no market-data server or paid data key is required.

Static Cloud9 mini-game deployment: https://eewnah1.github.io/Agentic-Quant-Operations/apps/cloud9/ — original dependency-free browser game with booth attract mode at `?booth=1`. Demo video: https://youtu.be/xq3aEp46iMk. Devpost submission: https://devpost.com/software/clutch-control.

## Inference configuration

The shared core checks these providers in order. None are required for deterministic local operation:

1. `NEBIUS_API_KEY` with `https://api.tokenfactory.nebius.com/v1/`
2. Transwarp TokenHub through `OPENAI_API_KEY`
3. Omniakey through `openAI2_API_KEY`
4. Free anonymous community inference as a rate-limited demonstration fallback for the Zyrelyx mesh

Set `NEBIUS_MODEL`, `TRANSWARP_MODEL`, or `OMNIAKEY_MODEL` to override model defaults. Never expose keys in browser JavaScript.

## Hackathon documentation

- [Codegeist: QuantRelease](apps/codegeist/README.md)
- [Nebius: QuantOps research copilot](docs/nebius.md)
- [Twilio: QuantOps Riskline voice copilot](docs/twilio.md)
- [Zyrelyx: QuantOps autonomous operations mesh](docs/zyrelyx.md)
- [Cloud9: Clutch Control mini-game](docs/cloud9.md)
- [AI-powered JetBrains workflow showcase](AI_SHOWCASE.md)
- [Open Agentic Web: portable quant network](docs/agentic-web.md)

## Legal and support

- [Privacy policy](PRIVACY.md)
- [Terms of service](TERMS.md)
- [Project issue tracker](https://github.com/eewnah1/Agentic-Quant-Operations/issues)

## License

MIT. See [LICENSE](LICENSE).
