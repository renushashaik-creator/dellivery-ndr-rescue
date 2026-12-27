"""Opt-in hosted pincode and native-script checks using a fresh sandbox tenant."""
import json
import os
import unittest
import urllib.request

from tms import BASE, TMS


def post(url, payload):
    request = urllib.request.Request(url, data=json.dumps(payload).encode(),
                                     headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=120) as response:
        return json.load(response)


@unittest.skipUnless(os.environ.get("RUN_LIVE_BONUS") == "1",
                     "Set RUN_LIVE_BONUS=1 and LIVE_PILOT_URL to check the hosted pilot")
class LiveBonusTests(unittest.TestCase):
    def test_native_scripts_and_pincode_serviceability(self):
        origin = os.environ["LIVE_PILOT_URL"].rstrip("/")
        key = post(BASE + "/v1/sandbox/tenants", {"name": "Bonus integration test"})["api_key"]
        tms = TMS(key)
        self.assertTrue(tms.request("/v1/pincodes/400013")["serviceable"])
        self.assertFalse(tms.request("/v1/pincodes/999999")["serviceable"])
        for lang, script, confirmation in (
            ("hi", r"[\u0900-\u097f]", "हाँ, सही है"),
            ("ta", r"[\u0b80-\u0bff]", "ஆம், சரி"),
        ):
            with self.subTest(language=lang):
                ndr = tms.request("/v1/sandbox/ndr", {
                    "reason_code": "ADDRESS_ISSUE", "language": lang, "customer_name": "Pilot test"})
                session = post(origin + "/api/eval/conversations", {"awb": ndr["awb"], "tms_api_key": key})
                self.assertRegex(session["messages"][0]["text"], script)
                path = origin + "/api/eval/conversations/" + session["conversation_id"] + "/messages"
                post(path, {"text": "Flat 302, Shanti Apartments, near SBI ATM, pincode 999999"})
                timeline = tms.request("/v1/shipments/" + ndr["awb"])["timeline"]
                self.assertFalse(any(e["event"] == "ADDRESS_UPDATED" for e in timeline))
                post(path, {"text": "Flat 302, Shanti Apartments, near SBI ATM, pincode 400013"})
                reply = post(path, {"text": confirmation})
                self.assertRegex(reply["messages"][0]["text"], script)
                timeline = tms.request("/v1/shipments/" + ndr["awb"])["timeline"]
                self.assertEqual(sum(e["event"] == "ADDRESS_UPDATED" for e in timeline), 1)
