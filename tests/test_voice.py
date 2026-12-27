import os
import tempfile
import unittest
from unittest.mock import patch
import app


class VoiceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = app.DB
        app.DB = os.path.join(self.tmp.name, "test.db")
        app.init()
        self.s, _ = app.start({"ndr_id": "N1", "awb": "A1", "reason_code": "CUSTOMER_NOT_REACHABLE",
                               "customer": {"phone": "9999999999"}}, "test-key")
        self.s.update(status="needs_ops", reminded=True, contacted_at=1)
        app.save(self.s)
        with app.db() as c:
            c.execute("INSERT INTO channel_contacts VALUES(?,?)", (self.s["id"], "9999999999"))

    def tearDown(self):
        app.DB = self.old
        self.tmp.cleanup()

    @patch("app.voice.configured", return_value=True)
    @patch("app.voice.eligible", return_value=True)
    @patch("app.voice.call", side_effect=TimeoutError())
    def test_uncertain_call_is_not_repeated(self, call, eligible, configured):
        app.voice_once(self.s["id"])
        app.voice_once(self.s["id"])
        self.assertEqual(call.call_count, 1)
        self.assertTrue(app.load(self.s["id"])["voice_attempted"])

    @patch("app.voice.configured", return_value=True)
    @patch("app.voice.eligible", return_value=True)
    @patch("app.voice.call")
    def test_optout_prevents_call(self, call, eligible, configured):
        with app.db() as c:
            c.execute("INSERT INTO opted VALUES(?,?)", (self.s["tenant"], self.s["contact"]))
        app.voice_once(self.s["id"])
        call.assert_not_called()
