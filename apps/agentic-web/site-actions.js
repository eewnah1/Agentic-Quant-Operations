import { App } from "./script.js";

class SiteActions {
  static registerActions(actions) {
    actions.register({
      name: "get_market_state",
      description: "Read the visible watchlist, supported asset universe, privacy and data facts, saved scenarios, and latest analysis. Call before answering questions about the page state or capabilities.",
      effect: "read",
      inputSchema: { type: "object", properties: {}, additionalProperties: false },
      execute: () => App.page.catalog(),
    });
    actions.register({
      name: "analyze_market",
      description: "Run browser quantitative analysis for up to 8 ticker symbols using the public market-data snapshot when available, with labeled deterministic scenario data only as fallback. Returns technical, portfolio-risk and allocation evidence plus a research memo. Use exact ticker symbols such as SPY, QQQ, AAPL, MSFT, NVDA, TLT, GLD or BTC-USD.",
      effect: "read",
      inputSchema: {
        type: "object",
        additionalProperties: false,
        required: ["symbols"],
        properties: {
          symbols: {
            type: "array",
            minItems: 1,
            maxItems: 8,
            items: { type: "string", maxLength: 12 },
            description: "Ticker symbols to analyze.",
          },
        },
      },
      execute: (args) => App.page.analyze(args),
    });
    actions.register({
      name: "update_watchlist",
      description: "Update the visible watchlist after the visitor asks for that change. This changes only page-local state and does not place trades.",
      effect: "write",
      inputSchema: {
        type: "object",
        additionalProperties: false,
        required: ["symbols"],
        properties: {
          symbols: {
            type: "array",
            minItems: 1,
            maxItems: 8,
            items: { type: "string", maxLength: 12 },
            description: "Replacement watchlist symbols.",
          },
        },
      },
      execute: (args) => App.page.setWatchlist(args.symbols),
    });
    actions.register({
      name: "save_scenario",
      description: "Save the latest analysis under a visitor-supplied scenario name in browser-local storage. Never save without a successful analysis in this tab.",
      effect: "write",
      inputSchema: {
        type: "object",
        additionalProperties: false,
        required: ["name"],
        properties: { name: { type: "string", maxLength: 60, description: "Scenario name chosen by the visitor." } },
      },
      execute: (args) => App.page.saveScenario(args),
    });
  }
}

export const registerActions = SiteActions.registerActions;
