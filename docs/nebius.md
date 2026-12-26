# Nebius AI Builder — QuantOps Nebius Copilot

QuantOps Nebius Copilot is an evidence-first portfolio risk research desk. It converts a list of tickers, portfolio weights, and a market-shock assumption into auditable quantitative evidence and a concise investment-committee memo.

The project is intentionally not “chatbot first”: deterministic analytics produce the evidence, then Nebius Token Factory performs structured risk-committee reasoning and final memo synthesis when configured. This makes the AI output easier to inspect, reproduce, and challenge.

## Direct Nebius Token Factory usage

The inference client calls Nebius Token Factory directly through its OpenAI-compatible API:

- base URL: `https://api.tokenfactory.nebius.com/v1/`
- environment variable: `NEBIUS_API_KEY`
- default model: `nvidia/Nemotron-3.5-Super-VL` (override with `NEBIUS_MODEL`)
- hosting provider: Nebius Token Factory public endpoint
- no third-party router, broker, or gateway is used

The default model is NVIDIA Nemotron 3.5 Super VL. QuantOps uses its text reasoning and structured-output capabilities for risk-committee analysis; the project does not need to be multimodal to benefit from the model's agentic reasoning and tool-use-oriented behavior.

`aqo_core.llm.complete_named_provider("nebius-token-factory", ...)` is a strict provider path: if `NEBIUS_API_KEY` is absent, it does not silently route through another inference provider. The UI then labels the result as deterministic fallback.

When configured, the project performs two direct Nebius calls:

1. **RiskCommittee** produces structured risk reasoning constrained by the deterministic quantitative evidence
2. **ReportWriter** writes the final investment-committee memo while correcting unsupported or unclear claims

## Agent network

1. **DataSteward** — records source, cache behavior, and observations per symbol
2. **CatalystResearcher** — retrieves current public catalysts through Tavily when configured
3. **MarketAnalyst** — computes trend, RSI, volatility, Sharpe, drawdown, and verdict evidence
4. **Backtester** — compares multiple momentum windows with turnover/cost sensitivity
5. **PortfolioRiskEngine** — computes weighted volatility, VaR, drawdown, covariance contributions, and diversification benefit
6. **StressTester** — estimates a transparent beta-weighted market shock by position
7. **AllocationOptimizer** — creates risk-capped, evidence-ranked target weights with explicit cash residual
8. **RiskCommittee** — uses direct Nebius inference for structured risk reasoning constrained by deterministic evidence
9. **ReportWriter** — uses direct Nebius Token Factory inference for memo synthesis and committee review

Every step is exposed in the dashboard’s execution trace as JSON so judges can inspect exactly what the system used.

## Live and local usage

Hosted backend dashboard:

```text
https://agentic-quant-operations.onrender.com/nebius/
```

Static mirror (uses the hosted API through CORS):

```text
https://eewnah1.github.io/Agentic-Quant-Operations/apps/nebius/
```

Run locally:

```bash
pip install -r requirements.txt
uvicorn api:app --host 0.0.0.0 --port 8000
# open http://localhost:8000/nebius/
```

Optional catalyst retrieval (Tavily preferred; MarketAux fallback):

```bash
export TAVILY_API_KEY="..."
# or
export MARKETAUX_API_KEY="..."
```

Optional direct Nebius inference:

```bash
export NEBIUS_API_KEY="..."
# optional override
export NEBIUS_MODEL="nvidia/Nemotron-3.5-Super-VL"
uvicorn api:app --host 0.0.0.0 --port 8000
```

API example:

```bash
curl -X POST http://localhost:8000/api/nebius/copilot \
  -H 'Content-Type: application/json' \
  -d '{"symbols":["SPY","QQQ","NVDA"],"weights":{"SPY":40,"QQQ":30,"NVDA":20,"CASH":10},"market_shock":-0.05,"days":180}'
```

## Demo script used for the video

1. Open the live dashboard and run the default SPY/QQQ/NVDA portfolio.
2. Show the headline risk score, stress impact, volatility, and inference status.
3. Inspect `PortfolioRiskEngine` to show weighted volatility, VaR, drawdown, and covariance contributions.
4. Inspect `StressTester` to show beta-weighted losses by position.
5. Compare backtest windows and transaction-cost sensitivity.
6. Read the committee memo and show that it is grounded in visible quantitative evidence.
7. Change the shock from −5% to −10% and rerun to show interactive what-if analysis.

## Reliability and cost controls

- deterministic fallback data keeps the demo usable even when market data or inference is unavailable
- provider strictness prevents accidental substitution of a non-Nebius router
- local analytics do the numerical work; hosted LLM inference is limited to synthesis/critique
- one shared FastAPI service hosts multiple hackathon surfaces, avoiding duplicate infrastructure
- GitHub Actions runs the unit test suite on every push
- Tavily is optional and server-side only; when configured it adds current public catalyst context and makes the project eligible for the Best Use of Tavily sponsor prize. MarketAux is a finance-news fallback so catalyst evidence remains available even before partner credits are claimed

## Disclaimer

Educational/research software only; not financial advice. Stress tests are transparent approximations, not forecasts.
