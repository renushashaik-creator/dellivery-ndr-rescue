"""Optional startup checks. Report fixed outcomes only, never credentials."""
import base64
import json
import os
import urllib.request

import model_intent


def run():
    if os.environ.get("PROVIDER_CHECK_ON_START") != "1":
        return
    if os.environ.get("OPENAI_API_KEY"):
        with_mode = os.environ.get("MODEL_FALLBACK")
        try:
            os.environ["MODEL_FALLBACK"] = "1"
            result = model_intent.classify("Please pay online")
            print("Provider check OpenAI:", "passed" if result == "prepaid" else "failed", flush=True)
        finally:
            if with_mode is None:
                os.environ.pop("MODEL_FALLBACK", None)
            else:
                os.environ["MODEL_FALLBACK"] = with_mode
    else:
        print("Provider check OpenAI: not configured", flush=True)
    sid = os.environ.get("TWILIO_ACCOUNT_SID")
    token = os.environ.get("TWILIO_AUTH_TOKEN")
    if not sid or not token:
        print("Provider check Twilio: not configured", flush=True)
        return
    auth = base64.b64encode((sid + ":" + token).encode()).decode()
    try:
        request = urllib.request.Request(
            "https://api.twilio.com/2010-04-01/Accounts/" + sid + ".json",
            headers={"Authorization": "Basic " + auth})
        with urllib.request.urlopen(request, timeout=15) as response:
            account = json.load(response)
        print("Provider check Twilio account:", "passed" if account.get("sid") == sid else "failed", flush=True)
    except (OSError, ValueError):
        print("Provider check Twilio account: failed", flush=True)
