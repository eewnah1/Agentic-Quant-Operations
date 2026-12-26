"""Configure a Twilio voice number for QuantOps Riskline without exposing credentials.

Required environment variables:
  TWILIO_ACCOUNT_SID plus either TWILIO_AUTH_TOKEN or TWILIO_API_KEY_SID/TWILIO_API_KEY_SECRET
Optional:
  TWILIO_FROM_NUMBER (existing number to configure)
  PUBLIC_BASE_URL (defaults to production Render URL)
"""
from __future__ import annotations

import os
import sys

import httpx

BASE = "https://api.twilio.com/2010-04-01"
PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", "https://agentic-quant-operations.onrender.com").rstrip("/")
VOICE_URL = PUBLIC_BASE_URL + "/twilio/twiml"


def request(method: str, path: str, **kwargs):
    sid = os.getenv("TWILIO_ACCOUNT_SID", "")
    token = os.getenv("TWILIO_API_KEY_SECRET") or os.getenv("TWILIO_AUTH_TOKEN", "")
    auth_user = os.getenv("TWILIO_API_KEY_SID") or sid
    if not sid or not token:
        raise SystemExit("Set TWILIO_ACCOUNT_SID and either TWILIO_AUTH_TOKEN or TWILIO_API_KEY_SID/TWILIO_API_KEY_SECRET")
    response = httpx.request(method, BASE + f"/Accounts/{sid}" + path, auth=(auth_user, token), timeout=20, **kwargs)
    if response.status_code >= 400:
        raise SystemExit(f"Twilio API {response.status_code}: {response.text[:500]}")
    return response.json()


def main() -> int:
    existing = request("GET", "/IncomingPhoneNumbers.json?PageSize=20").get("incoming_phone_numbers", [])
    configured = os.getenv("TWILIO_FROM_NUMBER", "")
    chosen = None
    if configured:
        chosen = next((row for row in existing if row.get("phone_number") == configured), None)
    elif existing:
        chosen = existing[0]

    data = {
        "VoiceUrl": VOICE_URL,
        "VoiceMethod": "POST",
        "StatusCallback": PUBLIC_BASE_URL + "/twilio/session-end",
        "StatusCallbackMethod": "POST",
    }
    if chosen:
        sid = chosen["sid"]
        updated = request("POST", f"/IncomingPhoneNumbers/{sid}.json", data=data)
        action = "configured"
    else:
        available = request(
            "GET",
            "/AvailablePhoneNumbers/US/Local.json?VoiceEnabled=true&SmsEnabled=true&PageSize=20",
        ).get("available_phone_numbers", [])
        if not available:
            raise SystemExit("No US voice/SMS numbers available")
        payload = dict(data)
        payload["PhoneNumber"] = available[0]["phone_number"]
        updated = request("POST", "/IncomingPhoneNumbers.json", data=payload)
        action = "purchased-and-configured"

    number = updated.get("phone_number", "")
    print(f"{action}: ***{number[-4:]} voice_url={updated.get('voice_url')}")
    print("Set TWILIO_FROM_NUMBER to the full purchased number in your secret store; do not commit it.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
