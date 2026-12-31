# Zyrelyx final validation report

Validation timestamp: **31 Dec 2026, 19:06–19:09 SGT**  
Deployment under test: `https://zyrelyx-quantops-mesh.onrender.com`  
Static judge mirror: `https://eewnah1.github.io/Agentic-Quant-Operations/apps/zyrelyx/`  
Live deployment commit under test: `b41e5b8`  
Application behavior last changed in: `5a59622` (later commits were documentation/workflow-only)  
Validation method: live HTTP endpoint checks plus a browser test of the GitHub Pages judge path; this document records the stable evidence.

## 1. Service health and configured inference route

`GET /health` returned HTTP **200** with:

- service: `agentic-quant-operations`
- configured inference providers: `nebius-token-factory`, `transwarp-tokenhub`
- preferred provider: `nebius-token-factory`
- final fallback: `deterministic-local-reasoner`

The live weighted-portfolio run used **Nebius Token Factory** with model `nvidia/Nemotron-3.5-Super-VL`; `fallback_used` was **false**. The deterministic fallback remains available for availability, but was not the source of that memo.

## 2. End-to-end API conformance

`GET /api/zyrelyx/selftest` returned HTTP **200** with overall `ok: true`: **9/9 checks passed** in a fresh uncached run.

| Check | Result | Recorded evidence |
|---|---:|---|
| objective-symbol-alias-parsing | PASS | aliases resolved to `NVDA`, `AAPL` |
| market-shock-parsing | PASS | extracted `-0.08` from an eight-percent shock objective |
| agent-order | PASS | Planner → DataConnector → MarketAnalyst/Backtester/RiskOfficer/StressExplorer → ReliabilityCritic → ReportWriter → EvidenceLedger |
| all-agents-contained | PASS | all 9 agents ended in completed/degraded states |
| concurrent-specialists | PASS | 4-worker pool; wall time 809.6 ms versus 1,154.7 ms serial worker sum; observed worker overlap `true` |
| memory-retrievable | PASS | sample run retrievable; durable SQLite rows present |
| guardrail-output | PASS | 4 actions, reliability 80, recommended mitigation present, shock improvement 5.31% in that sample |
| memo-produced | PASS | 1,061-character memo |
| audit-ledger-present | PASS | 64-character SHA-256 fingerprint and independent recomputation `true` |

The final conformance run completed in **2,708.8 ms** and also passed **9/9** checks.

## 3. Weighted portfolio and counterfactual mitigation evidence

A live POST `/api/zyrelyx/run` used the objective:

> Assess portfolio AAPL 35%, NVDA 25%, MSFT 20%, GOOGL 10%, cash 10% under a 6 percent market shock with counterfactual mitigations

Recorded run evidence:

- run id: `34b0ba6c772d`
- HTTP status: **200**
- agent count: **9**
- duration: **2,931.2 ms**
- reliability score: **92/100**
- audit verification endpoint: HTTP **200**, `ok: true`
- memo provider: `nebius-token-factory`
- memo model: `nvidia/Nemotron-3.5-Super-VL`
- deterministic fallback used: **false**
- effective parsed weights: AAPL **35%**, NVDA **25%**, MSFT **20%**, GOOGL **10%**, CASH **10%**
- cash-aware market exposure: **90%**
- cash scaling label: `linear cash-drag approximation; cash is zero-risk in this scenario model`

Portfolio risk evidence in that run:

- annualized volatility: **26.16%**
- annualized return: **-18.70%**
- daily 95% VaR: **-2.02%**
- max drawdown: **-21.27%**
- risk score: **64/100**

Scenario frontier evidence:

| Scenario | Portfolio impact | Severity |
|---|---:|---|
| 3% market shock | -2.02% | moderate |
| 5% market shock | -3.36% | elevated |
| 8% market shock | -5.37% | elevated |
| 12% market shock | -8.06% | severe |

Recommended counterfactual mitigation:

- name: **20% single-name cap**
- action: enforce concentration cap and move excess exposure to cash
- weights: AAPL 20%, NVDA 20%, MSFT 20%, GOOGL 10%, cash 30%
- modeled 6% shock impact: **-2.97%** versus current allocation
- modeled shock improvement: **1.06 percentage points**
- modeled risk score: **53/100**
- market exposure: **70%**
- modeled return tradeoff: **-0.93 percentage points** versus current allocation

This is evidence-grounded scenario analysis, not a claim of guaranteed future returns.

## 4. Retrieval, verification, and error handling

- `GET /api/zyrelyx/runs/8dbe4a5b7cc6` returned HTTP **200** with all **9** agents.
- `GET /api/zyrelyx/runs/8dbe4a5b7cc6/verify` returned HTTP **200** and `ok: true`.
- The expected and recomputed audit hashes both were `33427e0dc0243cf60e2e3e550e3e9c7ffa8e0a047e5a0d1facfe22b74f123c3d`.
- Verification scope: objective, ordered agent outputs, final stance/actions/memo.
- Missing run detail and missing verification lookups returned HTTP **404** with `{"ok": false, "error": "run-not-found"}`.

## 5. Runtime metrics and memory

`GET /api/zyrelyx/metrics` returned HTTP **200**. During validation it recorded:

- run execution started and completed counts
- cache hit count after repeat-objective execution
- degraded-agent event count: **0**
- persistence error count: **0**
- average duration: about **4.1 seconds** at the sampled instant
- registry rows and durable rows backed by SQLite

The static judge mirror displayed `cached trace` when a repeat objective returned a cached result, so cache reuse is visible rather than mistaken for a fresh execution.

## 6. Machine-readable architecture manifest

`GET /api/zyrelyx/manifest` returned HTTP **200** with:

- **9** agents and their inputs/outputs/failure modes
- execution pattern: planner → tool connector → concurrent specialist workers → critic → report writer → evidence ledger
- concurrency model: 4 specialist workers
- state memory model: bounded hot registry plus SQLite-backed durable memory
- **7** public guardrails
- verification endpoints: self-test, audit verification, metrics, and manifest

## 7. Browser judge-path validation

The GitHub Pages mirror was loaded in a browser and completed a live backend run:

- status: `Run c69a6e8d3be6 complete · cached trace`
- visible agent cards: **9**
- browser JavaScript errors: **0**
- counterfactual mitigation row visible: **yes**
- metrics endpoint visible: **yes**
- manifest endpoint visible: **yes**
- independent verification link visible: **yes**
- memo synthesis provider visible: **yes**

The backend-hosted mirror is also available at `https://zyrelyx-quantops-mesh.onrender.com/zyrelyx/`.

## 8. Repository test suite

The focused local suite passed before the final deployment:

```text
9 passed, 1 warning in 3.29s
```

Coverage includes mesh execution, durable retrieval after hot-memory eviction, explicit cash weights, cash exclusion from market data connectors, counterfactual mitigation output, independent audit verification, metrics, machine-readable manifest, missing-run 404 behavior, and rate-limited responses.

## 9. Demo video and Devpost evidence

- Demo video: `https://youtu.be/-HTyMUgZo0o`
- externally verified availability: **public**
- externally verified duration: **178 seconds**
- title: `QuantOps Autonomous Operations Mesh — Zyrelyx Technical Walkthrough`
- uploader display: `H Tan`
- Devpost gallery was replaced with four current evidence images covering the live dashboard, architecture, mitigation evidence, and deployed self-test.
- Devpost project links include the GitHub repository, static mirror, backend mirror, self-test, metrics, and machine-readable architecture manifest.

## 10. Modeling boundaries and assumptions

The implementation is deliberately transparent about its boundaries:

- market data uses snapshot/yfinance when available and deterministic synthetic fallback only for availability demonstrations;
- stress impacts are beta-weighted first-order estimates, not nonlinear portfolio re-pricing;
- cash is modeled as zero-risk with a linear cash-drag approximation;
- counterfactual mitigation comparison is scenario evidence, not investment advice or a return guarantee;
- the free public deployment is rate-limited and capacity-bounded to protect judge access;
- the audit fingerprint is an integrity fingerprint over the canonical trace payload, not a cryptographic identity system.

These boundaries are intentionally visible because accurate scope is part of engineering reliability.
