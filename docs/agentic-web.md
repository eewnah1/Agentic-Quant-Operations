# Open Agentic Web — Portable Quant Network

The Open Agentic Web surface publishes a conforming public agent network using ordinary web technology:

- `agent-manifest.json` — public network index
- `quant_ops.network.json` — resolved data-only Neuro SAN-compatible network definition
- `links.json` — publisher-owned peer-link map
- browser runtime — JavaScript execution in the page
- local site actions — grounded quantitative analysis, backtest, and risk-summary capabilities
- BYOK settings — visitor-controlled OpenAI-compatible router, model and key

The browser runtime treats peer instructions as untrusted data, uses explicit consent before third-party contact, keeps user keys out of network definitions and peer requests, bounds execution, and exposes execution status.

## Public artifacts

When served through the monorepo API, the primary network artifact is also available at `/agent-network.json` and `/.well-known/agent-network.json` for simple discovery. The spec-conforming manifest and resolved network live in `apps/agentic-web/`.
