"""Optional startup checks. Report fixed outcomes only, never credentials."""
import base64
import json
import os
import urllib.error
import urllib.request

def run():
    if os.environ.get("PROVIDER_CHECK_ON_START") != "1":
        return
    key = os.environ.get("OPENAI_API_KEY")
    if key:
        payload = {"model": os.environ.get("OPENAI_MODEL", "gpt-4.1-mini"),
                   "store": False, "input": "Reply with OK.", "max_output_tokens": 16}
        request = urllib.request.Request("https://api.openai.com/v1/responses",
            data=json.dumps(payload).encode(),
            headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                response.read()
            print("Provider check OpenAI: passed", flush=True)
        except urllib.error.HTTPError as exc:
            try:
                code = json.load(exc).get("error", {}).get("code")
            except (ValueError, AttributeError):
                code = None
            known = {"credit_balance_exhausted", "insufficient_quota", "rate_limit_exceeded",
                     "slow_down", "organization_spend_limit_exceeded", "project_spend_limit_exceeded",
                     "api_key_spend_limit_exceeded", "organization_usage_limit_exceeded"}
            print("Provider check OpenAI: HTTP", exc.code, code if code in known else "unclassified", flush=True)
        except OSError:
            print("Provider check OpenAI: connection failed", flush=True)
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
    except urllib.error.HTTPError as exc:
        print("Provider check Twilio account: HTTP", exc.code, flush=True)
    except (OSError, ValueError):
        print("Provider check Twilio account: failed", flush=True)
