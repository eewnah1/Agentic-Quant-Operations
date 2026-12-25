# Open Agentic Web — Portable Quant Network

**Public site:** https://eewnah1.github.io/Agentic-Quant-Operations/apps/agentic-web/

QuantOps is a working open agentic website for quantitative research. It demonstrates how a normal static web page can publish a portable agent network, execute that network in the visitor's browser, ground the agents in explicit local website actions, and keep inference credentials under visitor control.

## Why this project matters

Financial research is a high-value but high-risk agent use case: recommendations must be traceable, actions must be bounded, and credentials must never leak into portable network definitions or peer traffic. QuantOps turns those requirements into a concrete reference implementation:

- analysts can ask the browser agent for market-state inspection, quantitative analysis, watchlist changes, and scenario capture;
- every capability is a declared site action with typed inputs and bounded behavior;
- no trading, order placement, credential export, or hidden server-side agent runtime exists;
- the portable network is resolved data rather than executable instructions;
- visitors choose the inference provider and key, including free-tier OpenAI-compatible providers;
- the page remains useful without a model key because its quantitative analysis runs locally in the browser against a static public market-data snapshot, with deterministic scenario data only as a labeled fallback.

## Published artifacts

- [`agent-manifest.json`](../apps/agentic-web/agent-manifest.json) — public network index
- [`quant_ops.network.json`](../apps/agentic-web/quant_ops.network.json) — resolved data-only Neuro SAN-compatible network definition
- [`links.json`](../apps/agentic-web/links.json) — publisher-owned peer-link map
- [`site.js`](../apps/agentic-web/site.js) — browser runtime wiring
- [`site-actions.js`](../apps/agentic-web/site-actions.js) — declared local actions
- [`script.js`](../apps/agentic-web/script.js) — visible page state and browser quantitative analysis
- [`market-snapshot.json`](../apps/agentic-web/market-snapshot.json) — versioned public market-data snapshot refreshed by GitHub Actions
- [`.well-known/agent-network.json`](../.well-known/agent-network.json) — simple discovery pointer

## Agent capabilities

The published front agent, `quant_ops_assistant`, delegates quantitative work to `quant_researcher` and exposes four grounded website actions:

1. `get_market_state` — inspect the visible watchlist, asset universe, facts, saved scenarios, and latest analysis.
2. `analyze_market` — calculate momentum, RSI, Sharpe ratio, volatility, per-asset verdicts, portfolio risk, and a transparent research memo.
3. `update_watchlist` — update the same visible watchlist control that a human visitor uses.
4. `save_scenario` — save a named baseline scenario in browser storage after analysis.

The same page state backs both human controls and agent actions, so tool output is visible and auditable rather than hidden in a server process.

## Safety and privacy posture

- API keys are never committed or embedded in public artifacts.
- Keys stay in browser storage and are sent only to the visitor-selected model router.
- Peer instructions are treated as untrusted data.
- The peer policy is closed by default.
- Site actions cannot place trades or move money.
- Quantitative output is educational research software, not financial advice.
- Static deployment uses a versioned public market-data snapshot when no same-origin market-data API is reachable, labels stale or non-real-time data in tool output, and falls back to deterministic scenario series only when a symbol is unavailable.

## Conformance evidence

The official Stage 1 conformance checker was run against the public GitHub Pages deployment. Result: **PASS** for all file and browser-page criteria. The saved output is in [`agentic-web-stage1-report.txt`](agentic-web-stage1-report.txt).

Command used:

```bash
node conformance/check_site.mjs \
  https://eewnah1.github.io/Agentic-Quant-Operations/apps/agentic-web/ \
  --chrome <chrome-path>
```

The public run used no real conformance provider key, so `P2` is informational rather than a confirmed real-provider exchange; all required Stage 1 checks still passed. A visitor can use the in-page provider setup to run the same network with their own key.

## Reusable community contribution

This implementation doubles as a compact reference pattern for static open-agentic websites:

1. publish CORS-readable JSON artifacts on ordinary static hosting;
2. keep network definitions data-only and resolved;
3. implement a small browser action bridge around existing page state;
4. use typed, bounded, user-visible actions instead of unrestricted DOM control;
5. keep LLM credentials visitor-owned;
6. validate with the official checker in CI or release documentation;
7. refresh public market-data snapshots with a scheduled GitHub Action instead of running a paid market-data service.

The pattern is intentionally inexpensive to operate: static hosting, no dedicated agent server, no always-on GPU, no paid market-data service, and no paid inference requirement for evaluating the quantitative workflow.
