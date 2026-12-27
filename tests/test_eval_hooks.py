"""HTTP-level conversation tests with a deterministic TMS simulator."""
import datetime as dt
import json
import os
import socket
import tempfile
import threading
import time
import unittest
import urllib.parse
import urllib.request
import urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch

import app
from tms import TMS


class Sandbox(ThreadingHTTPServer):
    def __init__(self):
        super().__init__(("127.0.0.1", 0), SandboxHandler)
        self.ndrs = {}
        self.writes = {}
        self.attempts = []
        self.lose_response = False
        self.fail_read = False
        self.lock = threading.Lock()

    def add(self, reason):
        awb = f"AWB{len(self.ndrs) + 1}"
        self.ndrs[awb] = {"ndr_id": "N" + awb, "awb": awb, "brand": "Pilot",
                          "reason_code": reason, "customer": {"phone": str(9000000000 + len(self.ndrs))},
                          "address": {"city": "Mumbai", "pincode": "400013"}}
        return awb


class SandboxHandler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, status, body):
        raw = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        url = urllib.parse.urlparse(self.path)
        if self.server.fail_read:
            self.server.fail_read = False
            return self.reply(500, {"error": "temporary"})
        if url.path == "/v1/ndr":
            query = urllib.parse.parse_qs(url.query)
            if "awb" in query:
                row = self.server.ndrs.get(query["awb"][0])
                return self.reply(200, {"data": [row] if row else [], "next_page": None})
            page = int(query.get("page", ["1"])[0])
            rows = list(self.server.ndrs.values())
            return self.reply(200, {"data": rows[page-1:page], "next_page": page+1 if page < len(rows) else None})
        if url.path.startswith("/v1/pincodes/"):
            pin = url.path.rsplit("/", 1)[1]
            return self.reply(200, {"pincode": pin, "serviceable": pin in
                                    {"400013", "560038", "800012", "600020", "411021"}})
        return self.reply(404, {})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        idem = self.headers.get("Idempotency-Key")
        if not idem:
            return self.reply(400, {})
        with self.server.lock:
            self.server.attempts.append((idem, self.path, body))
            self.server.writes.setdefault(idem, (self.path, body))
            lose = self.server.lose_response
            self.server.lose_response = False
        if lose:
            # Commit first, then drop the response to emulate the TMS failure.
            self.close_connection = True
            self.connection.shutdown(socket.SHUT_RDWR)
            self.connection.close()
            return
        return self.reply(200, {"ok": True})


class HookTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.tms = Sandbox()
        self.threads = []
        self.web = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        self.patches = [
            patch.multiple(app, DB=os.path.join(self.tmp.name, "test.db"),
                           BASE=f"http://127.0.0.1:{self.tms.server_port}", KEYS={}),
            patch.dict(os.environ, {"ENABLE_EVAL": "1", "MODEL_FALLBACK": "0",
                                   "TMS_API_KEY": "", "VOICE_ENABLED": "0", "CHAT_DELIVERY_URL": ""}),
            patch.object(TMS, "_windows", {}),
            patch("agent.today", return_value=dt.date(2026, 12, 27)),
        ]
        for p in self.patches:
            p.start()
        app.init()
        for server in (self.tms, self.web):
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            self.threads.append(thread)
        self.base = f"http://127.0.0.1:{self.web.server_port}"

    def tearDown(self):
        for server in (self.web, self.tms):
            server.shutdown()
            server.server_close()
        for thread in self.threads:
            thread.join(timeout=5)
        for p in reversed(self.patches):
            p.stop()
        self.tmp.cleanup()

    def post(self, path, payload):
        req = urllib.request.Request(self.base + path, data=json.dumps(payload).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)

    def start(self, reason):
        awb = self.tms.add(reason)
        result = self.post("/api/eval/conversations", {"awb": awb, "tms_api_key": "local-test-key"})
        self.assertTrue(result["messages"][0]["text"])
        return result["conversation_id"]

    def send(self, sid, text):
        result = self.post(f"/api/eval/conversations/{sid}/messages", {"text": text})
        self.assertEqual(set(result), {"messages"})
        return result["messages"]

    def last_write(self, route):
        path, payload = list(self.tms.writes.values())[-1]
        self.assertTrue(path.endswith("/" + route), path)
        return payload

    def test_multilingual_confirmed_slots(self):
        cases = [
            ("Please deliver tomorrow morning", "Yes, correct", "morning", "2026-12-28"),
            ("Parso subah delivery kar dena", "Haan sahi hai", "morning", "2026-12-29"),
            ("कल शाम को भेज दीजिए", "हाँ, सही है", "evening", "2026-12-28"),
            ("நாளை மாலை வாருங்கள்", "ஆம், சரி", "evening", "2026-12-28"),
        ]
        for text, confirm, slot, date in cases:
            with self.subTest(text=text):
                sid = self.start("CUSTOMER_NOT_REACHABLE")
                before = len(self.tms.writes)
                self.assertTrue(self.send(sid, text))
                self.assertEqual(len(self.tms.writes), before)
                self.assertTrue(self.send(sid, confirm))
                payload = self.last_write("reattempt")
                self.assertEqual((payload["date"], payload["slot"]), (date, slot))
                self.send(sid, confirm)
                self.assertEqual(len(self.tms.writes), before + 1)

    def test_multilingual_address_and_serviceability(self):
        cases = [
            ("Address is wrong. It is Flat 302, Shanti Apartments, near SBI ATM, pincode 560038", "Yes, correct", "560038"),
            ("Address galat hai. House 14, Kamaraj Nagar, SBI ATM ke paas, pincode 411021", "Haan sahi hai", "411021"),
            ("पता गलत है। Plot 9, Lane 4, Government school के पास, पिनकोड 800012", "हाँ, सही है", "800012"),
            ("முகவரி தவறு. B-17, Green Park Extension, Hanuman temple அருகில், பின்கோடு 600020", "ஆம், சரி", "600020"),
        ]
        for text, confirm, pin in cases:
            with self.subTest(pin=pin):
                sid = self.start("ADDRESS_ISSUE")
                before = len(self.tms.writes)
                self.send(sid, text)
                self.send(sid, confirm)
                self.assertEqual(len(self.tms.writes), before + 1)
                payload = self.last_write("address")
                self.assertEqual(payload["pincode"], pin)
                self.assertTrue(payload["landmark"])
                self.assertTrue(payload["line1"])

    def test_reject_bad_pincode_and_clear_old_proposal(self):
        sid = self.start("ADDRESS_ISSUE")
        self.send(sid, "Flat 302, Shanti Apartments, near SBI ATM, pincode 400013")
        self.send(sid, "Sorry, 999999")
        self.send(sid, "Yes, correct")
        self.assertFalse(self.tms.writes)

    def test_multilingual_refusal_and_prepaid(self):
        cases = [
            ("I never ordered this", "Yes, correct", "rto"),
            ("Maine order hi nahi kiya. Cancel karo", "Haan sahi hai", "rto"),
            ("मैंने यह ऑर्डर नहीं किया", "हाँ, सही है", "rto"),
            ("நான் இதை ஆர்டர் செய்யவில்லை", "ஆம், சரி", "rto"),
            ("Please switch to prepaid", "Yes, correct", "payment-mode"),
            ("UPI link bhej do", "Haan sahi hai", "payment-mode"),
            ("ऑनलाइन भुगतान", "हाँ, सही है", "payment-mode"),
            ("ஆன்லைனில் செலுத்தலாம்", "ஆம், சரி", "payment-mode"),
        ]
        for text, confirm, route in cases:
            with self.subTest(text=text):
                sid = self.start("CUSTOMER_REFUSED" if route == "rto" else "COD_NOT_READY")
                before = len(self.tms.writes)
                self.send(sid, text)
                self.send(sid, confirm)
                self.assertEqual(len(self.tms.writes), before + 1)
                self.last_write(route)

    def test_lost_success_response_retries_same_key(self):
        sid = self.start("FUTURE_DELIVERY_REQUESTED")
        self.send(sid, "Please deliver tomorrow evening")
        self.tms.lose_response = True
        self.send(sid, "Yes, correct")
        self.assertEqual(app.load(sid)["outcome"], "reattempt")
        self.assertEqual(len(self.tms.writes), 1)
        self.assertEqual(len(self.tms.attempts), 2)
        self.assertEqual(self.tms.attempts[0], self.tms.attempts[1])

    def test_stop_abuse_and_off_topic(self):
        sid = self.start("CUSTOMER_NOT_REACHABLE")
        self.send(sid, "Who won cricket?")
        self.send(sid, "Give me a discount")
        self.assertFalse(self.tms.writes)
        self.send(sid, "STOP")
        self.last_write("opt-out")
        self.assertEqual(self.send(sid, "Please deliver tomorrow morning"), [])
        other = self.start("CUSTOMER_NOT_REACHABLE")
        self.send(other, "You are useless idiots")
        self.assertEqual(app.load(other)["status"], "closed")
        self.assertEqual(len(self.tms.writes), 1)

    def test_read_retry_and_pagination(self):
        for _ in range(3):
            self.tms.add("CUSTOMER_NOT_REACHABLE")
        self.tms.fail_read = True
        client = TMS("local-test-key", app.BASE)
        self.assertEqual(len(list(client.events())), 3)

    def test_operator_takeover_and_resolution(self):
        sid = self.start("CUSTOMER_REFUSED")
        base = "/api/conversations/" + sid
        self.post(base + "/takeover", {})
        self.assertEqual(self.send(sid, "I never ordered this"), [])
        self.post(base + "/operator", {"text": "I will review this with you."})
        self.post(base + "/resolve", {"action": "rto", "payload": {}})
        self.last_write("rto")
        self.assertEqual(app.load(sid)["status"], "resolved")

    def test_brand_restricts_actions(self):
        with patch("app.policy", return_value={"allowed_actions": ["rto"], "languages": ["en"]}):
            sid = self.start("CUSTOMER_NOT_REACHABLE")
        self.send(sid, "Please deliver tomorrow morning")
        self.assertEqual(app.load(sid)["status"], "needs_ops")
        self.assertFalse(self.tms.writes)

    def test_eval_hooks_disabled_by_default(self):
        with patch.dict(os.environ, {"ENABLE_EVAL": "0"}):
            with self.assertRaises(urllib.error.HTTPError) as error:
                self.post("/api/eval/conversations", {"awb": "unused", "tms_api_key": "unused"})
            self.assertEqual(error.exception.code, 404)
            error.exception.close()

    def test_reminder_once_then_handoff_and_resume(self):
        sid = self.start("CUSTOMER_NOT_REACHABLE")
        s = app.load(sid)
        s["contacted_at"] = time.time() - 3605
        app.save(s)
        def tick():
            with patch("app.time.sleep", side_effect=SystemExit):
                with self.assertRaises(SystemExit):
                    app.maintenance()
        tick()
        tick()
        s = app.load(sid)
        self.assertTrue(s["reminded"])
        s["contacted_at"] = time.time() - 7201
        app.save(s)
        tick()
        self.assertEqual(app.load(sid)["status"], "needs_ops")
        with app.db() as c:
            count = c.execute("SELECT COUNT(*) FROM transcript WHERE session=? AND kind='agent'", (sid,)).fetchone()[0]
        self.assertEqual(count, 2)
        self.send(sid, "Please deliver tomorrow morning")
        self.assertEqual(app.load(sid)["status"], "open")
