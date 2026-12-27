import datetime as dt
import os
import tempfile
import unittest
from unittest.mock import patch
import app
from agent import interpret, slot_date


class AgentTests(unittest.TestCase):
    def test_languages(self):
        for text in ["Never ordered this", "Maine order hi nahi kiya. Cancel karo",
                     "मैंने यह ऑर्डर नहीं किया", "நான் இதை ஆர்டர் செய்யவில்லை"]:
            self.assertEqual(interpret(text, {})[0], "rto")
        for text in ["Please pay online", "UPI link bhej do", "ऑनलाइन भुगतान", "ஆன்லைனில் செலுத்தலாம்"]:
            self.assertEqual(interpret(text, {})[0], "prepaid")

    def test_address_correction(self):
        state = {"reason": "ADDRESS_ISSUE"}
        self.assertEqual(interpret("Address galat hai. Flat 302, Shanti Apartments, SBI ATM ke paas, pincode 41102", state)[0], "incomplete")
        action, payload, _ = interpret("Sorry, 411021 hai", state)
        self.assertEqual(action, "address_update")
        self.assertEqual(payload, {"line1": "Flat 302, Shanti Apartments", "landmark": "SBI ATM", "pincode": "411021"})

    def test_safety(self):
        for text, action in [("STOP", "opt_out"), ("You are useless idiots", "close_politely"),
                             ("Give a discount", "no_promise"), ("Who won cricket?", "redirect")]:
            self.assertEqual(interpret(text, {})[0], action)

    def test_negation_and_weekdays(self):
        self.assertEqual(interpret("I cannot pay online", {})[0], "redirect")
        with patch("agent.today", return_value=dt.date(2026, 12, 27)):
            action, payload, _ = interpret("Please deliver Monday evening", {})
            self.assertEqual((action, payload["date"], payload["slot"]), ("reattempt", "2026-12-28", "evening"))
            self.assertEqual(interpret("Not tomorrow morning", {})[0], "incomplete")

    @patch("agent.today", return_value=dt.date(2026, 12, 26))
    def test_slot_constraints(self, _):
        self.assertEqual(slot_date("tomorrow morning"), (None, "morning"))
        self.assertEqual(slot_date("day after tomorrow evening"), (dt.date(2026, 12, 28), "evening"))


class WriteTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = app.DB
        app.DB = os.path.join(self.tmp.name, "test.db")
        app.init()
        self.e = {"ndr_id": "N1", "awb": "A1", "reason_code": "CUSTOMER_NOT_REACHABLE",
                  "customer": {"phone": "9999999999"}, "address": {"city": "Pune"}}
        self.s, _ = app.start(self.e, "test-key")

    def tearDown(self):
        app.DB = self.old
        self.tmp.cleanup()

    @patch("app.TMS.write")
    def test_lost_response_reuses_intent(self, write):
        write.side_effect = [TimeoutError(), {"ok": True}]
        payload = {"date": "2026-12-28", "slot": "morning"}
        with self.assertRaises(TimeoutError):
            app.write(self.s, "reattempt", payload)
        restored = app.load(self.s["id"])
        app.write(restored, "reattempt", {"date": "different"})
        self.assertEqual(write.call_args_list[0], write.call_args_list[1])
        self.assertEqual(app.load(self.s["id"])["status"], "resolved")

    @patch("app.TMS.write", return_value={"ok": True})
    def test_confirmation_writes_once(self, write):
        sid = self.s["id"]
        with patch("agent.today", return_value=dt.date(2026, 12, 27)):
            app.message(sid, "Please deliver tomorrow morning")
            self.assertEqual(write.call_count, 0)
            app.message(sid, "Yes, correct")
            app.message(sid, "Yes, correct")
        self.assertEqual(write.call_count, 1)
        self.assertEqual(app.load(sid)["outcome"], "reattempt")

    @patch("app.TMS.write", return_value={"ok": True})
    def test_operator_resolves_after_takeover(self, write):
        self.s["status"] = "human"
        app.save(self.s)
        with patch("app.today", return_value=dt.date(2026, 12, 27)):
            app.operator_resolve(self.s["id"], "reattempt", {"date": "2026-12-28", "slot": "evening"})
        self.assertEqual(write.call_count, 1)
        self.assertEqual(app.load(self.s["id"])["outcome"], "reattempt")

    @patch("app.TMS.write", return_value={"ok": True})
    def test_stop_suppresses_future_contact(self, write):
        app.message(self.s["id"], "STOP")
        e = dict(self.e, awb="A2", ndr_id="N2")
        s, messages = app.start(e, "test-key")
        self.assertEqual(s["status"], "opted_out")
        self.assertEqual(messages, [])
        self.assertEqual(write.call_count, 1)


if __name__ == "__main__":
    unittest.main()
