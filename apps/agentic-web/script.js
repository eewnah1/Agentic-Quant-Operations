// QuantOps public research page state. The visible controls and the browser agent
// use the same methods, so tool results match what the visitor sees.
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
        data: "Same-origin quantitative API using public market data when reachable and deterministic fallback data otherwise.",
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
    const response = await fetch("/api/analyze", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ symbols: clean, days: 180 }),
    });
    if (!response.ok) return { ok: false, reason: `The same-origin analysis API returned HTTP ${response.status}.` };
    const data = await response.json();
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
      ? `<strong>Latest run:</strong> ${latest.symbols.join(", ")} · risk ${latest.portfolioRiskScore}/100 · ${latest.inferenceProvider}<br>${latest.assets.map((a) => `${a.symbol}: ${a.verdict}`).join(" · ")}<br><span>${Object.keys(this.scenarios).length} saved scenario(s)</span>`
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
