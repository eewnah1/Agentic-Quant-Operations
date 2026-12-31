# QuantOps Autonomous Operations Mesh — Zyrelyx architecture

QuantOps Autonomous Operations Mesh is a production-style multi-agent system for quantitative operations. A user supplies a high-level objective; the mesh decomposes it into bounded tasks, executes specialist agents against quantitative tools, critiques the evidence, and emits a guarded operations memo with an inspectable execution trace.

Live entry point: `/zyrelyx/`  
Run API: `POST /api/zyrelyx/run`  
Conformance API: `GET /api/zyrelyx/selftest`  
Memory API: `GET /api/zyrelyx/runs` and `GET /api/zyrelyx/runs/{run_id}`  
Metrics API: `GET /api/zyrelyx/metrics`  
Machine-readable architecture manifest: `GET /api/zyrelyx/manifest`  
Audit verification API: `GET /api/zyrelyx/runs/{run_id}/verify`  
Resilient judge mirror: https://eewnah1.github.io/Agentic-Quant-Operations/apps/zyrelyx/  
Technical walkthrough: https://youtu.be/Dk4ywvSiwHI  
Final validation report: `docs/zyrelyx-validation.md`

## Why this is agentic rather than a prompt wrapper

The system uses a structured orchestration loop:

```text
objective
  → Planner
  → DataConnector
  → MarketAnalyst ─┐
  → Backtester     ├ concurrent specialist tool workers
  → RiskOfficer    │
  → StressExplorer─┘
  → ReliabilityCritic
  → ReportWriter
  → EvidenceLedger
  → versioned run memory + operations memo
```

Each agent emits structured JSON, a confidence estimate, duration, status, and error/fallback metadata. The orchestrator does not expose raw model output as the product; model synthesis is one component in a verifiable workflow.

## Agents

1. **Planner** — extracts explicit portfolio weights and known tickers, creates a bounded task graph, and applies operating guardrails.
2. **DataConnector** — routes market-data tools in a fallback chain: GitHub-refreshed snapshot → yfinance → deterministic synthetic market data. It reports row counts, freshness, and fallback counts.
3. **MarketAnalyst** — calculates close, moving averages, returns, RSI, volatility, Sharpe ratio, drawdown, trend score, verdicts, and evidence.
4. **Backtester** — validates simple momentum behavior deterministically before any narrative is generated.
5. **RiskOfficer** — aligns weighted portfolio returns and calculates volatility, Sharpe, drawdown, historical VaR, covariance risk contributions, diversification benefit, and beta-weighted objective-specific market-shock impact.
6. **StressExplorer** — evaluates a bounded 3%, 5%, 8%, and 12% downside frontier, identifies the first severe/extreme scenario, and compares inspectable counterfactual mitigations (halving the largest shock driver, concentration caps, diversified equal weights, and inverse-volatility defensive allocation) against the same market evidence.
7. **ReliabilityCritic** — inspects fallback use, risk threshold breaches, severe stress impact, and missing evidence. It produces warnings, reliability score, stance, and prioritized actions.
8. **ReportWriter** — synthesizes the committee-style operations memo through an OpenAI-compatible LLM provider when configured, then a free anonymous community inference fallback when reachable, with a deterministic memo fallback preserving availability.
9. **EvidenceLedger** — emits a deterministic SHA-256 canonical-JSON fingerprint over the objective, ordered agent outputs, and final stance/actions/memo so judges can verify trace integrity.

## Fault tolerance and latency controls

- Worker exceptions are contained at the agent-boundary and marked `degraded` instead of crashing the mesh.
- Market data uses cached repository snapshots first, keeping common runs fast and predictable.
- External LLM inference is optional and time-bounded; if unavailable or rate-limited, the mesh uses deterministic evidence-grounded synthesis.
- Quantitative outputs are reproducible and inspectable, so judges can verify the underlying workflow instead of trusting prose.
- Runs are stored in a bounded in-memory registry and a SQLite-backed durable memory layer (`ZYRELYX_DB_PATH`), so judges can retrieve and verify traces after memory eviction or process recycling. Identical objectives are cached briefly to protect the public demo from repeat-cost amplification, and the browser stores the latest trace locally for reload inspection.
- `GET /api/zyrelyx/selftest` performs a bounded end-to-end conformance run and reports judge-facing checks for symbol/shock parsing, agent order, worker containment, concurrency accounting, memory retrieval, guardrails plus counterfactual mitigation evidence, memo production, durable memory retrieval, and audit fingerprints.
- `GET /api/zyrelyx/runs/{run_id}/verify` independently recomputes the canonical-JSON SHA-256 fingerprint from stored objective/agent/final state and compares it with the emitted EvidenceLedger hash.
- `GET /api/zyrelyx/metrics` exposes run counts, cache hits, degraded-agent events, average latency, persistence errors, and memory-layer depth. Public run execution is protected by per-client rate limits and bounded concurrent execution slots.
- The GitHub Pages mirror tries a dedicated Zyrelyx Render endpoint first and the shared Render endpoint second, reducing the chance that shared-service edge rate limits block judge evaluation.

## API example

```bash
curl -X POST https://zyrelyx-quantops-mesh.onrender.com/api/zyrelyx/run \
  -H 'content-type: application/json' \
  -d '{"objective":"Analyze SPY QQQ NVDA for a risk-controlled allocation","days":180}'
```

Important response fields:

- `run_id`, `created_at`, `duration_ms`
- `orchestration.pattern`, `state`, `memory`, `fault_tolerance`
- `agents[]` with role, status, duration, confidence, structured output
- `final.memo`, `stance`, `actions`, `warnings`, `reliability_score`, `audit_hash`; verify the hash with `GET /api/zyrelyx/runs/{run_id}/verify`

A detailed scalability/guardrail operating model is in [`zyrelyx-production.md`](zyrelyx-production.md).

## Production scaling path

The current hackathon build intentionally runs on a low-cost shared FastAPI service. The production scaling path is:

- move the SQLite-backed run/audit memory contract into Transwarp Cognitive Database/object storage;
- execute larger quantitative validation and model inference on Transwarp compute;
- schedule recurring mesh runs through GitHub Actions or enterprise workflow infrastructure;
- add authenticated organization workspaces, notification channels, and approval gates before any real-money action.

This path preserves the same agent contracts while replacing ephemeral hackathon memory with durable enterprise state.
