# QuantOps Zyrelyx production scalability and guardrail plan

This document translates the hackathon deployment into a production operating model. The live submission intentionally remains small enough for judges to run, but the agent contracts are designed so the control plane, execution plane, memory layer, and model providers can scale independently.

## Target operating model

```text
tenant/user objective
  → authenticated API/control plane
  → policy validation + tenant budget checks
  → orchestration queue
  → stateless mesh workers
  → durable run/audit store
  → notification/report delivery
  → observability and incident response
```

The current demo collapses these planes into one bounded FastAPI service for inspectability. The important production boundary is already present in the code: planner/connector/specialists/critic/writer/ledger communicate through structured JSON state rather than hidden prompt state.

## Scaling path

| Layer | Hackathon implementation | Production replacement | Scaling reason |
|---|---|---|---|
| API/control plane | FastAPI endpoints with per-client rate limits | Authenticated multi-tenant API behind a load balancer | isolates tenant identity, quotas, abuse controls, and audit context |
| Orchestration | synchronous `run_autonomous_mesh` | queue-backed asynchronous run scheduler | smooths bursts, supports retries, priority classes, and long-running quantitative jobs |
| Specialist workers | four-worker thread pool | containerized worker pools or GPU/accelerated inference workers | CPU-bound quantitative work and model inference scale independently |
| Run memory | bounded registry + SQLite-backed durable memory | PostgreSQL/Transwarp Cognitive Database plus object storage for large traces | durable retrieval, tenant isolation, retention policy, and audit export |
| Market data | GitHub snapshot → yfinance → deterministic fallback | licensed market-data adapters with freshness SLAs | removes single-source dependency and makes data entitlements explicit |
| Model inference | provider fallback chain | routed enterprise inference with cost/latency policies | selects providers by workload, sensitivity, latency, and budget |
| Observability | `/api/zyrelyx/metrics` | Prometheus/OpenTelemetry traces, structured logs, alert thresholds | measures reliability rather than inferring it from anecdotes |
| Deployment | dedicated Render service + GitHub Pages mirror | multi-region containers with blue/green rollout | avoids shared-service rate-limit coupling and supports controlled rollback |

## Current production-grade controls already implemented

- Objective strings are whitespace-normalized and bounded; days and symbol counts are clamped.
- Worker exceptions are contained at the agent boundary and marked `degraded` rather than crashing the mesh.
- Specialist concurrency is explicit and instrumented with wall time, per-agent time, and overlap evidence.
- Public demo execution has per-client rate limits and bounded concurrent run slots.
- Repeated identical objectives are cached briefly to reduce cost amplification.
- Market-data and LLM provider failures degrade through explicit fallback layers.
- Empty model responses are rejected as provider failures.
- Runs are persisted to a SQLite-backed memory layer and remain retrievable after in-memory eviction.
- `/api/zyrelyx/metrics` exposes run counts, cache hits, degraded-agent events, average latency, persistence errors, and memory depth.
- `/api/zyrelyx/runs/{run_id}/verify` independently recomputes the run fingerprint from stored objective/agent/final state.
- Cash is modeled explicitly in weighted portfolio and counterfactual stress analysis instead of being treated as a market asset.
- Outputs are research workflows with uncertainty and disclaimers, not return promises or personalized financial advice.

## Production security and compliance additions

1. **Identity and tenancy:** require OIDC authentication, tenant-scoped run IDs, role-based access, and organization-level audit export.
2. **Secrets:** move provider keys into a managed secret store; rotate keys; never expose provider credentials to browser clients.
3. **Data governance:** classify market data and user objectives, apply retention windows, redact sensitive tenant text from logs, and document model-provider data handling.
4. **Abuse controls:** keep IP/device rate limits at the edge, add tenant quotas, implement run-cost estimation before execution, and alert on anomalous objective volume.
5. **Approval gates:** for any real-money or external action, require human approval, signed approval context, and separation between research recommendation and execution.
6. **Supply chain:** pin dependencies, run CI tests, scan containers, produce an SBOM, and deploy only signed images.
7. **Audit integrity:** persist canonical run payloads beside their fingerprints, chain organization-level audit batches, and provide exportable evidence bundles.

## Service-level objectives for a production pilot

- 99.5% monthly availability for the API/control plane.
- 95% of standard three-symbol mesh runs complete under 10 seconds when cached market snapshots are fresh.
- 100% of completed runs emit a trace fingerprint; verification failure is a critical incident.
- Degraded-agent rate below 2% excluding planned provider outages.
- Fallback-data rate visible per tenant and alerted when above threshold.
- Durable run retrieval available before a response is marked complete.

## Commercial use cases

- investment research operations copilots for small teams;
- treasury and risk-review pre-meeting evidence packs;
- quantitative strategy validation and reproducible research audit trails;
- enterprise agent-orchestration control planes where tool use, state, reliability, and evidence integrity must be inspectable.

The near-term commercial wedge is not automated trading. It is reducing the operational cost of producing consistent, reviewable, risk-aware research memos while preserving the evidence needed for compliance and internal governance.
