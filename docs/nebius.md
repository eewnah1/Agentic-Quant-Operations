# Nebius AI Builder — QuantOps Research Copilot

QuantOps is an agentic quantitative research desk powered by the shared `aqo_core` package. It ingests market data, computes deterministic technical/risk/backtest evidence, synthesizes portfolio allocations, and uses Nebius Token Factory for committee-quality narrative generation when `NEBIUS_API_KEY` is configured.

## Nebius usage

The inference client uses Nebius Token Factory's OpenAI-compatible API:

- base URL: `https://api.tokenfactory.nebius.com/v1/`
- environment variable: `NEBIUS_API_KEY`
- default model: `moonshotai/Kimi-K2.5` (override with `NEBIUS_MODEL`)

The project remains fully demonstrable without a key because all quantitative analytics and a deterministic report fallback run locally. This keeps inference cost low while making the Nebius-enabled upgrade explicit.

## Agent network

1. MarketAnalyst — technical/regime evidence
2. Backtester — momentum validation and benchmark comparison
3. RiskManager — volatility, drawdown, concentration and guardrails
4. PortfolioStrategist — allocation synthesis
5. ReportWriter — Nebius-hosted committee memo

## Run

```bash
pip install -r requirements.txt
uvicorn api:app --host 0.0.0.0 --port 8000
# open /nebius/
```

## Submission notes

Public source, Apache-2.0 license, reproducible local instructions, live dashboard path, and a three-minute demo script are included in this monorepo.
