#!/usr/bin/env python3
"""Start Twilio outgoing caller-ID verification for a user-owned phone number.

Twilio calls the number and asks the recipient to enter the returned six-digit
validation code. No credentials or phone numbers are written to disk.
"""
from __future__ import annotations

import os
import re
import sys

import requests


def main() -> int:
    account_sid = os.getenv("TWILIO_ACCOUNT_SID", "")
    auth_token = os.getenv("TWILIO_AUTH_TOKEN", "")
    phone = (sys.argv[1] if len(sys.argv) > 1 else os.getenv("TWILIO_VERIFY_NUMBER", "")).strip()
    if not account_sid or not auth_token:
        print("Set TWILIO_ACCOUNT_SID and TWILIO_AUTH_TOKEN", file=sys.stderr)
        return 2
    if not re.fullmatch(r"\+\d{8,15}", phone):
        print("Usage: python scripts/verify_twilio_caller_id.py +16505550123", file=sys.stderr)
        return 2
    url = f"https://api.twilio.com/2010-04-01/Accounts/{account_sid}/OutgoingCallerIds.json"
    response = requests.post(url, auth=(account_sid, auth_token), data={"PhoneNumber": phone, "FriendlyName": "QuantOps Riskline judge/recipient"}, timeout=30)
    if response.status_code not in (200, 201):
        try:
            detail = response.json().get("message", response.text[:240])
        except Exception:
            detail = response.text[:240]
        print(f"Twilio verification start failed {response.status_code}: {detail}", file=sys.stderr)
        return 1
    data = response.json()
    code = data.get("validation_code") or data.get("validationCode")
    print(f"Twilio is calling the number ending in {phone[-4:]}.")
    if code:
        print(f"Answer the call and enter validation code: {code}")
    else:
        print("Verification started; follow the instructions in the call.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
