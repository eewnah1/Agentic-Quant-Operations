from __future__ import annotations

import re
from typing import Any

from .analytics import stress_test_portfolio, technical_snapshot, weighted_portfolio_snapshot
from .data import load_many, load_ohlcv
from .llm import complete

COMMON_TICKERS = {
    "SPY", "QQQ", "DIA", "IWM", "AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "TLT", "GLD",
    "BTC-USD", "ETH-USD", "TSLA", "AMD", "AVGO", "NFLX", "JPM", "XOM", "VOO", "VTI", "CASH",
}

ALIASES = {
    "apple": "AAPL",
    "microsoft": "MSFT",
    "nvidia": "NVDA",
    "amazon": "AMZN",
    "google": "GOOGL",
    "alphabet": "GOOGL",
    "meta": "META",
    "facebook": "META",
    "tesla": "TSLA",
    "netflix": "NFLX",
    "broadcom": "AVGO",
    "bitcoin": "BTC-USD",
    "ethereum": "ETH-USD",
    "ether": "ETH-USD",
    "gold": "GLD",
    "treasuries": "TLT",
    "treasury": "TLT",
    "bonds": "TLT",
    "cash": "CASH",
    "nasdaq": "QQQ",
    "qqq": "QQQ",
    "s and p": "SPY",
    "s&p": "SPY",
    "spy": "SPY",
    "s p y": "SPY",
    "q q q": "QQQ",
    "qq": "QQQ",
    "n v d a": "NVDA",
    "a a p l": "AAPL",
    "m s f t": "MSFT",
    "t s l a": "TSLA",
    "dow": "DIA",
    "russell": "IWM",
}

WORD_NUMBERS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
    "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
    "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20,
    "thirty": 30, "forty": 40, "fourty": 40, "fifty": 50, "sixty": 60, "seventy": 70,
    "eighty": 80, "ninety": 90, "hundred": 100,
}

STOP_WORDS = {
    "A", "AN", "AND", "ARE", "AT", "FOR", "FROM", "HOW", "IN", "IS", "IT", "ME", "MY", "OF", "ON", "OR", "THE",
    "TO", "UP", "DOWN", "WHAT", "WHEN", "WITH", "SHOW", "TELL", "ABOUT", "RISK", "PRICE", "MARKET", "STOCK",
    "ANALYZE", "ANALYSIS", "CHECK", "LOOK", "PLEASE", "PORTFOLIO", "MOMENTUM", "STRESS", "TEST", "PERCENT",
}


def _symbol_for_token(token: str) -> str | None:
    raw = token.strip().upper().strip(".,;'")
    if raw in COMMON_TICKERS and raw not in STOP_WORDS:
        return raw
    return None


def extract_symbols(text: str) -> list[str]:
    lowered = " " + re.sub(r"[^a-zA-Z0-9&\-\s]", " ", text.lower()) + " "
    found: list[str] = []

    def add(symbol: str | None) -> None:
        if symbol and symbol not in found:
            found.append(symbol)

    for alias, symbol in sorted(ALIASES.items(), key=lambda item: len(item[0]), reverse=True):
        if re.search(rf"(?<![a-z0-9]){re.escape(alias)}(?![a-z0-9])", lowered):
            add(symbol)
    for token in re.findall(r"\b[A-Z][A-Z.-]{0,7}\b", text):
        add(_symbol_for_token(token))
    for token in re.findall(r"\b[A-Za-z]{2,5}\b", text):
        symbol = _symbol_for_token(token)
        if symbol in COMMON_TICKERS and token.lower() not in ALIASES:
            add(symbol)
    return [s for s in found if s != "CASH"]


def _number_value(raw: str) -> float | None:
    raw = raw.strip().lower().replace("-", " ")
    try:
        return float(raw)
    except ValueError:
        pass
    parts = [WORD_NUMBERS.get(part) for part in raw.split()]
    if parts and all(part is not None for part in parts):
        if len(parts) == 2 and parts[1] == 100:
            return float(parts[0] * 100)
        return float(sum(parts))
    return None


def parse_portfolio(text: str) -> dict[str, float]:
    """Parse spoken allocations such as '40% SPY, thirty percent QQQ, rest cash'."""
    normalized = text.lower().replace("per cent", "percent")
    aliases = dict(ALIASES)
    for ticker in COMMON_TICKERS:
        aliases.setdefault(ticker.lower(), ticker)
    symbol_names = sorted(aliases, key=len, reverse=True)
    symbol_pattern = "|".join(re.escape(name) for name in symbol_names)
    number = r"(?:\d+(?:\.\d+)?|zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fourty|fifty|sixty|seventy|eighty|ninety|hundred)"
    weights: dict[str, float] = {}

    def canonical(raw: str) -> str | None:
        return aliases.get(raw.strip().lower())

    def record(symbol_raw: str, number_raw: str) -> None:
        symbol = canonical(symbol_raw)
        value = _number_value(number_raw)
        if symbol and value is not None and 0 < value <= 100:
            weights[symbol] = value

    before = re.compile(
        rf"(?<![a-z0-9])(?P<sym>{symbol_pattern})(?![a-z0-9])\s+(?:at|is|of)?\s*(?P<num>{number})\s*(?:percent|%)",
        re.IGNORECASE,
    )
    after = re.compile(
        rf"(?<![a-z0-9])(?P<num>{number})\s*(?:percent|%)\s*(?:in|of|to)?\s*(?P<sym>{symbol_pattern})(?![a-z0-9])",
        re.IGNORECASE,
    )
    for match in before.finditer(normalized):
        record(match.group("sym"), match.group("num"))
    for match in after.finditer(normalized):
        record(match.group("sym"), match.group("num"))
    if not weights:
        return {}
    if "rest" in normalized and "cash" in normalized and sum(weights.values()) < 100:
        weights["CASH"] = max(0.0, 100.0 - sum(weights.values()))
    return weights

SPEAK_NAMES = {
    "AAPL": "Apple",
    "MSFT": "Microsoft",
    "NVDA": "Nvidia",
    "AMZN": "Amazon",
    "GOOGL": "Alphabet",
    "META": "Meta",
    "TSLA": "Tesla",
    "NFLX": "Netflix",
    "AVGO": "Broadcom",
    "AMD": "A M D",
    "JPM": "J P Morgan",
    "XOM": "Exxon Mobil",
    "TLT": "long-term Treasuries",
    "GLD": "gold",
    "BTC-USD": "Bitcoin",
    "ETH-USD": "Ethereum",
    "CASH": "cash",
}


def speak_symbol(symbol: str) -> str:
    if symbol in SPEAK_NAMES:
        return SPEAK_NAMES[symbol]
    if len(symbol) <= 5 and symbol.isalpha():
        return " ".join(symbol)
    return symbol


def pct(value: float, digits: int = 1) -> str:
    return f"{value * 100:.{digits}f}%"


def _verdict(snapshot: dict[str, Any]) -> tuple[str, str]:
    score = 0
    reasons = []
    if snapshot.get("trend_score", 0) >= 1:
        score += 2
        reasons.append("positive trend structure")
    elif snapshot.get("trend_score", 0) <= -1:
        score -= 2
        reasons.append("negative trend structure")
    if snapshot.get("rsi_14", 50) > 72:
        score -= 1
        reasons.append("overbought momentum")
    elif snapshot.get("rsi_14", 50) < 32:
        score += 1
        reasons.append("mean-reversion setup")
    if snapshot.get("sharpe", 0) > 0.8:
        score += 1
        reasons.append("attractive risk-adjusted return")
    if snapshot.get("volatility", 0) > 0.45:
        score -= 1
        reasons.append("high volatility")
    if score >= 2:
        verdict = "constructive"
    elif score <= -2:
        verdict = "defensive"
    else:
        verdict = "neutral and risk-controlled"
    return verdict, ", ".join(reasons[:2]) or "mixed evidence"


def analyze_symbol(symbol: str) -> dict[str, Any]:
    frame, source = load_ohlcv(symbol, 180)
    snapshot = technical_snapshot(frame)
    verdict, evidence = _verdict(snapshot)
    return {"symbol": symbol, "snapshot": snapshot, "verdict": verdict, "evidence": evidence, "source": source}


def _portfolio_report(weights: dict[str, float]) -> dict[str, Any]:
    market_symbols = [s for s in weights if s != "CASH"]
    frames, sources = load_many(market_symbols, 180)
    report = weighted_portfolio_snapshot(frames, weights)
    report["sources"] = sources
    return report


def portfolio_answer(weights: dict[str, float]) -> tuple[str, str]:
    report = _portfolio_report(weights)
    if report.get("error"):
        return "I could not match those holdings to market data. Please restate the portfolio using liquid tickers such as SPY, QQQ, Apple, Microsoft, Nvidia, gold, treasury, or cash.", ""
    allocation = ", ".join(f"{round(weight)}% {speak_symbol(symbol)}" for symbol, weight in weights.items())
    contributions = report.get("risk_contributions") or {}
    top = sorted(contributions.items(), key=lambda item: item[1], reverse=True)[:2]
    drivers = " and ".join(speak_symbol(symbol) for symbol, _ in top) or "the largest positions"
    summary = (
        f"Portfolio: {allocation}. Weighted volatility {pct(report['volatility'])}, "
        f"95% daily VaR {pct(abs(report['var_95']))}, max drawdown {pct(abs(report['max_drawdown']))}, "
        f"risk score {report['risk_score']} of 100. Main risk drivers: {drivers}."
    )
    total = sum(weights.values())
    completion = ""
    if total < 99.5:
        completion = f" I heard {total:.0f} percent total. If anything is missing, say only the missing allocation."
    answer = (
        f"Portfolio locked in: {allocation}. Weighted volatility is {pct(report['volatility'])}, "
        f"daily 95 percent value at risk is {pct(abs(report['var_95']))}, and the risk score is {report['risk_score']} out of 100. "
        f"Main risk drivers are {drivers}.{completion} You can now ask for a market shock stress test or a mitigation plan."
    )
    return answer, summary


def stress_answer(weights: dict[str, float], prompt: str) -> tuple[str, str, dict[str, Any]]:
    market_symbols = [s for s in weights if s != "CASH"]
    frames, _ = load_many(market_symbols, 180)
    magnitude = None
    match = re.search(r"(?:down|drops?|falls?|shock|crash|drawdown)\s+(?:by\s+)?(?:a\s+)?(\d+(?:\.\d+)?)", prompt.lower())
    if match:
        magnitude = float(match.group(1)) / 100
    if magnitude is None:
        word = re.search(r"(?:down|drops?|falls?|shock|crash|drawdown)\s+(?:by\s+)?(one|two|three|four|five|six|seven|eight|nine|ten)", prompt.lower())
        if word:
            magnitude = (WORD_NUMBERS.get(word.group(1)) or 5) / 100
    shock = -abs(magnitude or 0.05)
    result = stress_test_portfolio(frames, weights, shock)
    if result.get("error"):
        return result["error"], "", result
    positions = result.get("positions") or []
    worst = positions[0] if positions else {}
    driver = speak_symbol(result.get("largest_driver") or worst.get("symbol", "the largest position"))
    severity = result["severity"]
    impact_text = pct(abs(result["portfolio_impact"]))
    mitigation = (
        f"First mitigation: trim or hedge {driver}, then add treasury, gold, or cash diversification rather than spreading risk across correlated growth names."
    )
    summary = (
        f"Stress test: {pct(abs(shock))} equity shock implies approximately {impact_text} portfolio loss, severity {severity}. "
        f"Largest driver {result.get('largest_driver')}. {mitigation}"
    )
    answer = (
        f"Stress result: a {pct(abs(shock))} equity shock implies approximately {impact_text} portfolio downside, a {severity} reading. "
        f"The largest driver is {driver}, with an estimated beta of {worst.get('beta', 1)}. {mitigation} This is a transparent scenario estimate, not a prediction or financial advice."
    )
    return answer, summary, result


def answer_prompt(prompt: str, state: dict[str, Any]) -> dict[str, Any]:
    text = " ".join((prompt or "").strip().split())
    lower = text.lower()
    if not text:
        return {"kind": "empty", "text": "I did not catch that. Please repeat the ticker, portfolio, or stress-test request.", "llm_eligible": False}
    if any(word in lower for word in ["goodbye", "bye", "hang up", "end call", "that's all", "thats all"]):
        return {"kind": "end", "text": "Riskline complete. Stay disciplined, size positions first, and validate before acting. Goodbye.", "end": True, "llm_eligible": False}
    if "help" in lower or lower in {"hi", "hello", "hey", "start"} or "what can you do" in lower:
        return {
            "kind": "help",
            "text": "I can analyze a ticker, lock in a spoken portfolio, run a market-shock stress test, give a mitigation plan, or text the audit summary. Try saying: my portfolio is forty percent SPY, thirty percent QQQ, twenty percent Nvidia, and ten percent cash.",
            "llm_eligible": False,
        }
    if "repeat" in lower or lower == "again":
        last = state.get("last_answer")
        return {"kind": "repeat", "text": last or "There is no prior answer to repeat yet. Ask for a ticker, portfolio, or stress test first.", "llm_eligible": False}
    sms_requested = (
        "text me" in lower
        or "text the" in lower
        or "sms" in lower
        or "send me" in lower
        or "send the" in lower
        or "message me" in lower
        or ("summary" in lower and any(term in lower for term in ["text", "test", "send", "message"]))
    )
    if sms_requested:
        if state.get("last_summary"):
            return {"kind": "sms", "text": "I am sending the latest risk action summary to the caller number now.", "sms": state["last_summary"], "llm_eligible": False}
        return {"kind": "sms-empty", "text": "There is no completed risk summary yet. Give me a portfolio or ticker first, then ask me to text the plan.", "llm_eligible": False}

    wants_stress = any(term in lower for term in ["stress", "shock", "crash", "drawdown", "what if", "down five", "market falls", "market drops"])
    weights = parse_portfolio(text)
    if wants_stress:
        use_weights = weights or state.get("portfolio") or {"SPY": 50, "QQQ": 30, "TLT": 10, "GLD": 10}
        answer, summary, result = stress_answer(use_weights, text)
        state["portfolio"] = use_weights
        state["last_summary"] = summary
        state["last_analysis"] = result
        state["last_answer"] = answer
        return {"kind": "stress", "text": answer, "summary": summary, "analysis": result, "llm_eligible": True}

    if weights and (len(weights) >= 2 or "portfolio" in lower or "percent" in lower or "%" in lower):
        existing = state.get("portfolio") or {}
        replace = (
            not existing
            or len(weights) >= 3
            or sum(weights.values()) >= 95
            or "new portfolio" in lower
            or "reset portfolio" in lower
            or "change portfolio" in lower
        )
        merged = weights if replace else {**existing, **weights}
        answer, summary = portfolio_answer(merged)
        state["portfolio"] = merged
        state["last_summary"] = summary
        state["last_answer"] = answer
        return {"kind": "portfolio", "text": answer, "summary": summary, "llm_eligible": True}

    if "mitigation" in lower or "action plan" in lower or "reduce risk" in lower or "hedge" in lower:
        portfolio = state.get("portfolio")
        if portfolio:
            answer, summary, result = stress_answer(portfolio, "stress down five percent")
            mitigation = (
                "Mitigation plan: first cap the largest risk contributor, second diversify into treasury or gold rather than correlated growth, "
                "third set a drawdown escalation threshold, and fourth re-check liquidity before adding exposure. " + summary
            )
            state["last_summary"] = mitigation
            state["last_answer"] = mitigation
            return {"kind": "mitigation", "text": mitigation, "summary": mitigation, "llm_eligible": True}
        return {"kind": "mitigation-empty", "text": "Give me the portfolio first. For example: forty percent SPY, thirty percent QQQ, twenty percent Nvidia, and ten percent cash.", "llm_eligible": False}

    symbols = extract_symbols(text)
    if symbols or any(term in lower for term in ["analyze", "analysis", "ticker", "market", "risk", "momentum", "price"]):
        symbols = symbols[:3] or ["SPY", "QQQ"]
        analyses = [analyze_symbol(symbol) for symbol in symbols]
        parts = []
        summary_parts = []
        for item in analyses:
            snap = item["snapshot"]
            spoken = speak_symbol(item["symbol"])
            parts.append(
                f"{spoken} is {item['verdict']} near {snap.get('close', 0):.2f}; RSI {snap.get('rsi_14', 50):.0f}, volatility {pct(snap.get('volatility', 0))}, Sharpe {snap.get('sharpe', 0):.1f}"
            )
            summary_parts.append(
                f"{item['symbol']}: {item['verdict']}, close {snap.get('close', 0):.2f}, RSI {snap.get('rsi_14', 50):.0f}, volatility {pct(snap.get('volatility', 0))}, Sharpe {snap.get('sharpe', 0):.2f}; evidence {item['evidence']}"
            )
        answer = ". ".join(parts) + ". This is quantitative analysis, not financial advice; validate liquidity and current data before acting."
        if len(analyses) == 1:
            answer += " You can ask for a portfolio stress test or mitigation plan next."
        summary = "Ticker analysis. " + " | ".join(summary_parts)
        state["last_summary"] = summary
        state["last_analysis"] = analyses
        state["last_answer"] = answer
        return {"kind": "ticker", "text": answer, "summary": summary, "analysis": analyses, "llm_eligible": True}

    fallback = (
        "I can help with live quantitative risk triage, but I did not understand that request. "
        "Say a ticker, describe portfolio percentages, or ask what happens if equities fall five percent."
    )
    state["last_answer"] = fallback
    return {"kind": "fallback", "text": fallback, "llm_eligible": True}


def enhance_answer_with_llm(kind: str, prompt: str, answer: str, evidence: Any = None) -> str:
    """Use the configured OpenAI-compatible model for natural phrasing, with deterministic fallback."""
    system = (
        "You are QuantOps Riskline, a concise institutional voice assistant. Rewrite the answer for a phone call. "
        "Preserve every number and uncertainty caveat, use natural spoken language, stay under 70 words, and never promise returns or give personalized financial advice."
    )
    user = f"Caller said: {prompt}\nDeterministic answer: {answer}\nEvidence: {evidence or 'not supplied'}"
    result = complete(system, user, max_tokens=150, timeout=2, use_free_fallback=False)
    if not result.text:
        return answer
    cleaned = " ".join(result.text.strip().split())
    if len(cleaned) < 40 or len(cleaned) > 700:
        return answer
    return cleaned
