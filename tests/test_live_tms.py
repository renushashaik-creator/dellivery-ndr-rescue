"""Opt-in integration test against a newly created sandbox tenant."""
import datetime as dt
import json
import os
import tempfile
import unittest
import urllib.request
from unittest.mock import patch

import app
from agent import today
from tms import BASE, TMS


@unittest.skipUnless(os.environ.get("RUN_LIVE_TMS") == "1", "Set RUN_LIVE_TMS=1 to use the sandbox")
class LiveTMSTests(unittest.TestCase):
    def test_all_writes_and_lost_response(self):
        req = urllib.request.Request(BASE + "/v1/sandbox/tenants",
            data=json.dumps({"name": "NDR integration tests"}).encode(),
            headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=30) as response:
            key = json.load(response)["api_key"]
        tms = TMS(key)
        date = today() + dt.timedelta(days=1)
        if date.weekday() == 6:
            date += dt.timedelta(days=1)
        cases = [
            ("ADDRESS_ISSUE", "Address galat hai. Flat 302, Shanti Apartments, Sector 21, near SBI ATM, pincode 400013", "Haan sahi hai", "address_update", "ADDRESS_UPDATED"),
            ("COD_NOT_READY", "Please switch to prepaid", "Yes, correct", "prepaid", "PAYMENT_LINK_SENT"),
            ("CUSTOMER_REFUSED", "I never ordered this. Cancel it.", "Yes, correct", "rto", "RTO_CONFIRMED"),
            ("CUSTOMER_NOT_REACHABLE", f"Please deliver {date.isoformat()} morning", "Yes, correct", "reattempt", "REATTEMPT_SCHEDULED"),
            # The sandbox may reuse customer numbers, so opt out last.
            ("CUSTOMER_NOT_REACHABLE", "STOP", None, "opt_out", "CUSTOMER_OPTED_OUT"),
        ]
        old_db = app.DB
        try:
            with tempfile.TemporaryDirectory() as folder:
                app.DB = os.path.join(folder, "live.db")
                app.init()
                for reason, text, confirmation, expected, event in cases:
                    with self.subTest(action=expected):
                        e = tms.request("/v1/sandbox/ndr", {"reason_code": reason, "language": "en", "customer_name": "Pilot verification"})
                        s, _ = app.start(e, key)
                        app.message(s["id"], text)
                        if expected == "reattempt":
                            original = TMS.write
                            def lost_response(client, *args):
                                original(client, *args)
                                raise TimeoutError("Simulated response lost after commit")
                            with patch.object(TMS, "write", lost_response):
                                app.message(s["id"], confirmation)
                            pending = app.load(s["id"])["intent"]
                            app.write(app.load(s["id"]), pending["action"], pending["payload"])
                        elif confirmation:
                            app.message(s["id"], confirmation)
                        self.assertEqual(app.load(s["id"])["outcome"], expected)
                        snapshot = app.sync_one(s["id"])
                        self.assertEqual(sum(x["event"] == event for x in snapshot["timeline"]), 1)
        finally:
            app.DB = old_db
