import os
import tempfile
import unittest
from unittest.mock import patch
import app


class SyncTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = app.DB
        app.DB = os.path.join(self.tmp.name, "test.db")
        app.init()
        self.s, _ = app.start({"ndr_id": "N1", "awb": "A1", "reason_code": "CUSTOMER_REFUSED",
                               "customer": {"phone": "9999999999"}}, "test-key")

    def tearDown(self):
        app.DB = self.old
        self.tmp.cleanup()

    @patch("app.TMS.request")
    def test_timeline_is_imported_once(self, request):
        request.return_value = {"status": "RTO_CONFIRMED", "timeline": [
            {"at": "2026-01-01T10:00:00Z", "event": "RTO_CONFIRMED", "detail": "Returned"}]}
        app.sync_one(self.s["id"])
        app.sync_one(self.s["id"])
        with app.db() as c:
            count = c.execute("SELECT COUNT(*) FROM events WHERE kind='tms_rto_confirmed'").fetchone()[0]
        self.assertEqual(count, 1)
        self.assertEqual(app.load(self.s["id"])["status"], "closed")
        self.assertEqual(app.metrics()["rto_rate_pct"], 100)

    def test_contact_is_not_inferred_from_creation(self):
        self.assertEqual(app.metrics()["contacted"], 0)
        app.contact(self.s["id"], "Chat opened")
        app.contact(self.s["id"], "Chat opened")
        self.assertEqual(app.metrics()["contacted"], 1)
