"""Check a running pilot. The optional live check creates a sandbox shipment."""
import argparse
import json
import urllib.request

from tms import BASE, TMS


def fetch(url, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    request = urllib.request.Request(url, data=data,
                                     headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=120) as response:
        return response.read()


def verify(origin, live=False):
    origin = origin.rstrip("/")
    health = json.loads(fetch(origin + "/healthz"))
    if health.get("status") != "ok":
        raise RuntimeError("Health check failed")
    if b"Dellivery" not in fetch(origin + "/"):
        raise RuntimeError("Console did not load")
    print("Health and console checks passed")
    if not live:
        return
    tenant = json.loads(fetch(BASE + "/v1/sandbox/tenants", {"name": "Deployment verification"}))
    key = tenant["api_key"]
    tms = TMS(key)
    ndr = tms.request("/v1/sandbox/ndr", {
        "reason_code": "CUSTOMER_REFUSED", "language": "en", "customer_name": "Pilot verification"})
    session = json.loads(fetch(origin + "/api/eval/conversations", {"awb": ndr["awb"], "tms_api_key": key}))
    if not session["messages"]:
        raise RuntimeError("No initial message")
    path = origin + "/api/eval/conversations/" + session["conversation_id"] + "/messages"
    for text in ("I never ordered this. Cancel it.", "Yes, correct"):
        reply = json.loads(fetch(path, {"text": text}))
        if not reply["messages"]:
            raise RuntimeError("No agent reply")
    shipment = tms.request("/v1/shipments/" + ndr["awb"])
    if sum(e["event"] == "RTO_CONFIRMED" for e in shipment["timeline"]) != 1:
        raise RuntimeError("Expected exactly one RTO confirmation")
    print("Hosted evaluation hook and TMS write-back checks passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("origin", help="Pilot origin, for example https://example.onrender.com")
    parser.add_argument("--live-tms", action="store_true",
                        help="Create a fresh sandbox tenant and verify a write through the eval hooks")
    args = parser.parse_args()
    verify(args.origin, args.live_tms)
