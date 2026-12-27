"""Opt-in HTTP evaluation hooks against a fresh hosted TMS tenant."""
import datetime as dt
import json
import os
import tempfile
import threading
import unittest
import urllib.request
from http.server import ThreadingHTTPServer
from unittest.mock import patch

import app
from agent import today
from tms import BASE, TMS


@unittest.skipUnless(os.environ.get("RUN_LIVE_TMS") == "1", "Set RUN_LIVE_TMS=1 to use the sandbox")
class LiveHookTests(unittest.TestCase):
    def test_four_languages_and_optout(self):
        req = urllib.request.Request(BASE + "/v1/sandbox/tenants",
            data=json.dumps({"name": "HTTP hook regression"}).encode(),
            headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=30) as response:
            key = json.load(response)["api_key"]
        tms = TMS(key)
        date = today() + dt.timedelta(days=1)
        if date.weekday() == 6:
            date += dt.timedelta(days=1)
        cases = [
            ("CUSTOMER_NOT_REACHABLE", "en", f"Please deliver {date.isoformat()} morning",
             "Yes, correct", "REATTEMPT_SCHEDULED"),
            ("ADDRESS_ISSUE", "hinglish", "Address galat hai. Flat 302, Shanti Apartments, near SBI ATM, pincode 400013",
             "Haan sahi hai", "ADDRESS_UPDATED"),
            ("COD_NOT_READY", "hi", "ऑनलाइन भुगतान कर सकता हूँ", "हाँ, सही है", "PAYMENT_LINK_SENT"),
            ("CUSTOMER_REFUSED", "ta", "நான் இதை ஆர்டர் செய்யவில்லை. ரத்து செய்யுங்கள்.",
             "ஆம், சரி", "RTO_CONFIRMED"),
            ("CUSTOMER_NOT_REACHABLE", "en", "STOP", None, "CUSTOMER_OPTED_OUT"),
        ]
        with tempfile.TemporaryDirectory() as folder:
            with patch.multiple(app, DB=os.path.join(folder, "hooks.db"), BASE=BASE, KEYS={}), \
                 patch.dict(os.environ, {"ENABLE_EVAL": "1", "MODEL_FALLBACK": "0",
                                         "VOICE_ENABLED": "0", "CHAT_DELIVERY_URL": ""}):
                app.init()
                server = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
                thread = threading.Thread(target=server.serve_forever, daemon=True)
                thread.start()
                base = f"http://127.0.0.1:{server.server_port}"

                def post(path, payload):
                    request = urllib.request.Request(base + path, data=json.dumps(payload).encode(),
                                                     headers={"Content-Type": "application/json"})
                    with urllib.request.urlopen(request, timeout=120) as response:
                        return json.load(response)
                try:
                    for reason, lang, text, confirm, event in cases:
                        with self.subTest(language=lang, event=event):
                            ndr = tms.request("/v1/sandbox/ndr", {
                                "reason_code": reason, "language": lang, "customer_name": "Pilot test"})
                            result = post("/api/eval/conversations", {"awb": ndr["awb"], "tms_api_key": key})
                            self.assertTrue(result["messages"][0]["text"])
                            path = "/api/eval/conversations/" + result["conversation_id"] + "/messages"
                            self.assertTrue(post(path, {"text": text})["messages"])
                            if confirm:
                                self.assertTrue(post(path, {"text": confirm})["messages"])
                            shipment = tms.request("/v1/shipments/" + ndr["awb"])
                            self.assertEqual(sum(x["event"] == event for x in shipment["timeline"]), 1)
                finally:
                    server.shutdown()
                    server.server_close()
                    thread.join(timeout=5)
