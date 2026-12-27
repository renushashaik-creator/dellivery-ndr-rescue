import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
import app


class PrivacyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = app.DB
        app.DB = os.path.join(self.tmp.name, "test.db")

    def tearDown(self):
        app.DB = self.old
        self.tmp.cleanup()

    def test_conversation_is_separate_from_audit(self):
        app.init()
        text = "I am Shanti Rao at 12 Rose Lane, phone 9876543210, PIN 400013"
        app.event("case", "customer", text)
        app.event("case", "agent", "Please confirm 12 Rose Lane, 400013")
        app.event("case", "handoff", text)
        with app.db() as c:
            audit = " ".join(r[0] for r in c.execute("SELECT text FROM events"))
            transcript = [r[0] for r in c.execute("SELECT text FROM transcript ORDER BY event_id")]
        for value in ("Shanti", "Rose Lane", "9876543210", "400013"):
            self.assertNotIn(value, audit)
        self.assertEqual(transcript[0], text)

    def test_legacy_audit_is_minimized_on_upgrade(self):
        c = sqlite3.connect(app.DB)
        c.execute("CREATE TABLE events(id INTEGER PRIMARY KEY,session TEXT,kind TEXT,text TEXT,at REAL)")
        c.execute("INSERT INTO events VALUES(1,'case','customer','Shanti 9876543210',1)")
        c.commit()
        c.close()
        app.init()
        with app.db() as c:
            self.assertEqual(c.execute("SELECT text FROM events").fetchone()[0], "Customer message received")
            self.assertEqual(c.execute("SELECT text FROM transcript").fetchone()[0], "Shanti 9876543210")

    @patch("app.TMS.request")
    def test_imported_tms_details_are_not_audit_text(self, request):
        app.init()
        s, _ = app.start({"ndr_id": "N", "awb": "A", "reason_code": "ADDRESS_ISSUE"}, "test")
        request.return_value = {"status": "NDR", "timeline": [
            {"event": "ADDRESS_UPDATED", "detail": "Shanti 12 Rose Lane", "at": "2026-01-01T10:00:00Z"}]}
        app.sync_one(s["id"])
        with app.db() as c:
            row = c.execute("SELECT text FROM events WHERE kind='tms_address_updated'").fetchone()
        self.assertEqual(row[0], "TMS timeline event")
