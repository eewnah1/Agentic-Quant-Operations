// QuantOps public research page state. The visible controls and the browser agent
// use the same methods, so tool results match what the visitor sees.
const STATIC_HOST = /(^|\.)github\.io$/i.test(window.location.hostname);

function hashSeed(text) {
  let h = 2166136261;
  for (const ch of text) {
    h ^= ch.charCodeAt(0);
    h = Math.imul(h, 16777619);
  }
  return h >>> 0;
}

function rng(seed) {
  let a = seed >>> 0;
  return () => {
    a += 0x6d2b79f5;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function round(value, digits = 2) {
  const scale = 10 ** digits;
  return Math.round((value + Number.EPSILON) * scale) / scale;
}

let marketSnapshotPromise = null;

function loadMarketSnapshot() {
  if (!marketSnapshotPromise) {
    marketSnapshotPromise = fetch("./market-snapshot.json")
      .then((response) => (response.ok ? response.json() : null))
      .catch(() => null);
  }
  return marketSnapshotPromise;
}

function browserQuantitativeAnalysis(symbols, days = 180, snapshot = null) {
  const market = {};
  for (const symbol of symbols) {
    const random = rng(hashSeed(symbol));
    const snapshotPoints = snapshot?.symbols?.[symbol]?.points || [];
    let closes = [];
    let evidence = "Browser-local deterministic scenario series; use a validated live market-data source before financial decisions.";
    if (snapshotPoints.length >= 80) {
      const selected = snapshotPoints.slice(-days);
      closes = selected.map((point) => Number(point.close)).filter((value) => Number.isFinite(value) && value > 0);
      const last = selected.at(-1);
      const date = last?.t ? new Date(last.t * 1000).toISOString().slice(0, 10) : "unknown date";
      evidence = `Static public market-data snapshot sourced from Yahoo Finance, last close ${date}; not real-time and not financial advice.`;
    }
    if (closes.length < 80) {
      let price = 70 + (hashSeed(symbol) % 240);
      const drift = 0.00015 + random() * 0.00075;
      const vol = 0.008 + random() * 0.018;
      closes = [];
      for (let i = 0; i < days; i += 1) {
        const cycle = Math.sin((i / 23) + random() * 0.025) * 0.0015;
        const shock = (random() - 0.5) * 2 * vol;
        price *= 1 + drift + cycle + shock;
        closes.push(price);
      }
    }
    const returns = closes.slice(1).map((v, i) => v / closes[i] - 1);
    const mean = returns.reduce((a, b) => a + b, 0) / returns.length;
    const variance = returns.reduce((a, b) => a + (b - mean) ** 2, 0) / Math.max(returns.length - 1, 1);
    const stdev = Math.sqrt(variance);
    const close = closes.at(-1);
    const momentum20 = close / closes.at(-21) - 1;
    const momentum60 = close / closes.at(-61) - 1;
    const trendScore = Math.max(0, Math.min(100, 50 + momentum20 * 320 + momentum60 * 170));
    const gains = [];
    const losses = [];
    for (let i = closes.length - 14; i < closes.length; i += 1) {
      const change = closes[i] / closes[i - 1] - 1;
      gains.push(Math.max(change, 0));
      losses.push(Math.max(-change, 0));
    }
    const avgGain = gains.reduce((a, b) => a + b, 0) / 14;
    const avgLoss = losses.reduce((a, b) => a + b, 0) / 14;
    const rsi14 = avgLoss === 0 ? 100 : 100 - 100 / (1 + avgGain / avgLoss);
    const sharpe = stdev ? (mean / stdev) * Math.sqrt(252) : 0;
    const annualVol = stdev * Math.sqrt(252);
    const verdict = trendScore >= 66 && rsi14 < 74 ? "constructive momentum" : trendScore <= 38 || rsi14 > 78 ? "defensive / reduce exposure" : "neutral / monitor";
    market[symbol] = {
      symbol,
      close: round(close),
      trend_score: round(trendScore, 1),
      rsi_14: round(rsi14, 1),
      sharpe: round(sharpe),
      annual_volatility: round(annualVol, 3),
      momentum_20d: round(momentum20 * 100, 1),
      verdict,
      evidence,
    };
  }
  const rows = Object.values(market);
  const concentration = 1 / Math.max(rows.length, 1);
  const avgVol = rows.reduce((a, r) => a + r.annual_volatility, 0) / rows.length;
  const defensive = rows.filter((r) => r.verdict.includes("defensive")).length / rows.length;
  const portfolioRisk = Math.max(5, Math.min(95, avgVol * 135 + concentration * 18 + defensive * 22));
  const memo = `Browser-local research memo: portfolio risk is ${round(portfolioRisk, 1)}/100 across ${rows.length} asset(s). The strongest construction is ${rows.slice().sort((a, b) => b.trend_score - a.trend_score)[0]?.symbol}; the largest defensive concern is ${rows.slice().sort((a, b) => b.annual_volatility - a.annual_volatility).at(-1)?.symbol}. Calculations use the static public market-data snapshot when available and deterministic scenario data otherwise. This is an agentic-web quantitative demonstration, not investment advice.`;
  return {
    steps: [
      { output: market },
      { output: { mode: snapshot ? "browser-local-market-snapshot" : "browser-local-deterministic" } },
      { output: { portfolio_risk_score: round(portfolioRisk, 1), concentration, average_volatility: round(avgVol, 3) } },
      { output: { mode: "equal-risk illustrative allocation" } },
      { output: { memo, provider: "browser-local-quantitative-router" } },
    ],
  };
}

export class App {
  static page = null;

  constructor() {
    this.watchlist = ["SPY", "QQQ", "AAPL"];
    this.scenarios = JSON.parse(localStorage.getItem("quantops-scenarios") || "{}");
    this.latest = null;
    this.status = document.querySelector("#page-status");
    this.watchlistInput = document.querySelector("#watchlist");
    this.output = document.querySelector("#manual-output");
    this.scenarioName = document.querySelector("#scenario-name");
  }

  catalog() {
    return {
      watchlist: [...this.watchlist],
      assetUniverse: ["SPY", "QQQ", "DIA", "IWM", "AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "TLT", "GLD", "BTC-USD", "ETH-USD"],
      facts: {
        purpose: "Browser-native quantitative research network with portable agent instructions and visitor-controlled inference.",
        data: "Quantitative analysis runs in the browser. A same-origin market-data API is used when reachable; otherwise the site uses a static public market-data snapshot, with deterministic scenario data only as a labeled fallback.",
        privacy: "AI provider keys stay in browser storage and are sent only to the selected inference router. Peer networks never receive them.",
        limits: "Educational research only; not financial advice. Maximum 8 symbols per run. Analysis can be stale or wrong and must be validated.",
      },
      scenarios: this.scenarios,
      latestAnalysis: this.latest,
    };
  }

  async analyze(args = {}) {
    const symbols = Array.isArray(args.symbols) ? args.symbols : String(args.symbols || this.watchlist.join(",")).split(/[,\s]+/).filter(Boolean);
    const clean = [...new Set(symbols.map((s) => String(s).toUpperCase().replace(/[^A-Z0-9.-]/g, "")).filter(Boolean))].slice(0, 8);
    if (!clean.length) return { ok: false, reason: "Provide at least one valid ticker symbol.", field: "symbols" };
    let data = null;
    if (!STATIC_HOST) {
      try {
        const response = await fetch("/api/analyze", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ symbols: clean, days: 180 }),
        });
        if (response.ok) data = await response.json();
      } catch (_error) {
        data = null;
      }
    }
    if (!data) {
      const snapshot = await loadMarketSnapshot();
      data = browserQuantitativeAnalysis(clean, 180, snapshot);
    }
    const market = data.steps?.[0]?.output || {};
    const risk = data.steps?.[2]?.output || {};
    const writer = data.steps?.[4]?.output || {};
    this.latest = {
      symbols: clean,
      portfolioRiskScore: risk.portfolio_risk_score,
      assets: Object.values(market).map((row) => ({
        symbol: row.symbol,
        close: row.close,
        trendScore: row.trend_score,
        rsi14: row.rsi_14,
        sharpe: row.sharpe,
        verdict: row.verdict,
        evidence: row.evidence,
      })),
      memo: writer.memo,
      inferenceProvider: writer.provider,
      generatedAt: new Date().toISOString(),
    };
    this.renderManual();
    return { ok: true, ...this.latest };
  }

  saveScenario(args = {}) {
    const name = String(args.name || "").trim().slice(0, 60);
    if (!name) return { ok: false, reason: "A scenario name is required.", field: "name" };
    if (!this.latest) return { ok: false, reason: "Run an analysis before saving a scenario.", field: "analysis" };
    this.scenarios[name] = { ...this.latest, savedAt: new Date().toISOString() };
    localStorage.setItem("quantops-scenarios", JSON.stringify(this.scenarios));
    this.renderManual();
    return { ok: true, name, scenarioCount: Object.keys(this.scenarios).length, scenario: this.scenarios[name] };
  }

  setWatchlist(symbols) {
    const clean = [...new Set((Array.isArray(symbols) ? symbols : String(symbols).split(/[,\s]+/)).map((s) => String(s).toUpperCase().replace(/[^A-Z0-9.-]/g, "")).filter(Boolean))].slice(0, 8);
    if (!clean.length) return { ok: false, reason: "Provide at least one valid ticker symbol.", field: "symbols" };
    this.watchlist = clean;
    if (this.watchlistInput) this.watchlistInput.value = clean.join(",");
    this.renderManual();
    return { ok: true, watchlist: clean };
  }

  renderManual() {
    if (this.watchlistInput) this.watchlistInput.value = this.watchlist.join(",");
    if (!this.output) return;
    const latest = this.latest;
    this.output.innerHTML = latest
      ? `<strong>Latest run:</strong> ${latest.symbols.join(", ")} · risk ${latest.portfolioRiskScore}/100 · ${latest.inferenceProvider}<table class="metrics"><thead><tr><th>Asset</th><th>Close</th><th>Trend</th><th>RSI</th><th>Sharpe</th><th>Verdict</th></tr></thead><tbody>${latest.assets.map((a) => `<tr><td><b>${a.symbol}</b></td><td>${a.close}</td><td>${a.trendScore}</td><td>${a.rsi14}</td><td>${a.sharpe}</td><td>${a.verdict}</td></tr>`).join("")}</tbody></table><span>${Object.keys(this.scenarios).length} saved scenario(s) · browser-local calculation, not financial advice</span>`
      : `<strong>No analysis yet.</strong> Run the network or ask the assistant. ${Object.keys(this.scenarios).length} saved scenario(s).`;
  }
}

const page = new App();
App.page = page;
page.renderManual();

document.querySelector("#run-manual")?.addEventListener("click", async () => {
  document.querySelector("#page-status").textContent = "Running quantitative network…";
  const result = await page.analyze({ symbols: page.watchlistInput?.value || page.watchlist });
  document.querySelector("#page-status").textContent = result.ok ? "Analysis complete." : result.reason;
});
document.querySelector("#save-manual")?.addEventListener("click", () => {
  const result = page.saveScenario({ name: document.querySelector("#scenario-name")?.value });
  document.querySelector("#page-status").textContent = result.ok ? `Saved scenario ${result.name}.` : result.reason;
});
