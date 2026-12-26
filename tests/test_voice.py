from fastapi.testclient import TestClient

from api import app
from aqo_core.voice import answer_prompt, parse_portfolio


def test_spoken_portfolio_parser_digits_and_words():
    digits = parse_portfolio("my portfolio is 40 percent SPY, 30 percent QQQ, 20 percent nvidia and 10 percent cash")
    words = parse_portfolio("my portfolio is forty percent SPY, thirty percent QQQ, twenty percent Nvidia, and ten percent cash")
    assert digits == {"SPY": 40.0, "QQQ": 30.0, "NVDA": 20.0, "CASH": 10.0}
    assert words == digits


def test_fragmented_speech_portfolio_merges_allocations():
    assert parse_portfolio("40%spy 30% q q q") == {"SPY": 40.0, "QQQ": 30.0}
    state = {}
    first = answer_prompt("twenty percent nvidia and ten percent cash", state)
    assert first["kind"] == "portfolio"
    answer_prompt("forty percent s p y", state)
    answer_prompt("thirty percent q q q", state)
    assert state["portfolio"] == {"NVDA": 20.0, "CASH": 10.0, "SPY": 40.0, "QQQ": 30.0}


def test_voice_portfolio_stress_and_sms_flow():
    state = {}
    portfolio = answer_prompt("my portfolio is forty percent SPY, thirty percent QQQ, twenty percent Nvidia, and ten percent cash", state)
    assert portfolio["kind"] == "portfolio"
    assert "risk score" in portfolio["text"]
    stress = answer_prompt("what if the market drops five percent?", state)
    assert stress["kind"] == "stress"
    assert "scenario estimate" in stress["text"]
    sms = answer_prompt("text me the summary", state)
    assert sms["kind"] == "sms"
    assert "Stress test" in sms["sms"]
    for phrase in ["send me the summary", "message me the summary", "send the summary", "text the summary"]:
        assert answer_prompt(phrase, state)["kind"] == "sms"


def test_ticker_answer_is_bounded_and_guardrailed():
    result = answer_prompt("analyze nvidia", {})
    assert result["kind"] == "ticker"
    assert "Nvidia" in result["text"]
    assert "not financial advice" in result["text"]
    assert len(result["text"]) < 500


def test_twiml_and_simulation_endpoints():
    client = TestClient(app)
    twiml = client.get("/twilio/twiml")
    assert twiml.status_code == 200
    assert "<Gather" in twiml.text
    assert 'input="speech dtmf"' in twiml.text
    assert "/twilio/gather" in twiml.text
    gather = client.post("/twilio/gather", data={"CallSid": "CAtest", "From": "+6512345678", "SpeechResult": "analyze apple"})
    assert gather.status_code == 200
    assert "Apple" in gather.text or "A A P L" in gather.text
    assert "<Gather" in gather.text
    end = client.post("/twilio/gather", data={"CallSid": "CAtest", "Digits": "9"})
    assert "<Hangup/>" in end.text
    response = client.post("/twilio/simulate", json={"prompt": "analyze apple"})
    assert response.status_code == 200
    body = response.json()
    assert body["kind"] == "ticker"
    assert "not financial advice" in body["text"]


def test_conversation_relay_mode(monkeypatch):
    monkeypatch.setenv("TWILIO_VOICE_MODE", "conversation-relay")
    client = TestClient(app)
    twiml = client.get("/twilio/twiml")
    assert "ConversationRelay" in twiml.text
    assert "turnDetection=\"true\"" in twiml.text
    assert "applicationReconnect=\"true\"" in twiml.text


def test_outbound_trigger_requires_token():
    client = TestClient(app)
    response = client.post("/twilio/outbound-call", data={"token": "wrong", "to": "+6512345678"})
    assert response.status_code == 200
    assert response.json()["error"] == "invalid-trigger-token"


def test_stress_parses_spoken_and_numeric_custom_shocks():
    from aqo_core.voice import stress_answer
    weights = {"SPY": 0.5, "QQQ": 0.3, "TLT": 0.2}
    answer, _, result = stress_answer(weights, "what if the market drops eight percent")
    assert "8.0%" in answer
    answer, _, result = stress_answer(weights, "what if market drops 12 percent")
    assert "12.0%" in answer
