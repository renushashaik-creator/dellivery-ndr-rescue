import hashlib
import datetime as dt
import json
import os
import re
import sqlite3
import threading
import time
import uuid
import urllib.request
import outcomes
import voice
import whatsapp
import model_intent
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs

from agent import WORDS, DETAILS, initial, interpret, today
from tms import TMS

ROOT = Path(__file__).resolve().parent
DB = os.environ.get("DB_PATH", str(ROOT / "pilot.sqlite3"))
LOCK = threading.RLock()
KEYS = {}
BASE = os.environ.get("TMS_BASE", "https://d2fx6o52qv8n2b.cloudfront.net")
POLICY_FILE = os.environ.get("BRAND_CONFIG", str(ROOT / "brands.json"))


def policy(brand):
    try:
        config = json.loads(Path(POLICY_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        config = {}
    return {**config.get("default", {}), **config.get("brands", {}).get(brand, {})}


@contextmanager
def db():
    c = sqlite3.connect(DB, timeout=30)
    c.row_factory = sqlite3.Row
    try:
        with c:
            yield c
    finally:
        c.close()


def init():
    with db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS sessions(id TEXT PRIMARY KEY, awb TEXT, ndr TEXT,
          tenant TEXT, state TEXT, created REAL, updated REAL);
        CREATE UNIQUE INDEX IF NOT EXISTS session_ndr ON sessions(tenant,ndr);
        CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, session TEXT,
          kind TEXT, text TEXT, at REAL);
        CREATE TABLE IF NOT EXISTS transcript(event_id INTEGER PRIMARY KEY, session TEXT,
          kind TEXT, text TEXT, at REAL);
        CREATE TABLE IF NOT EXISTS opted(tenant TEXT, awb TEXT, PRIMARY KEY(tenant,awb));
        CREATE TABLE IF NOT EXISTS outbox(id TEXT PRIMARY KEY, session TEXT, phone TEXT,
          text TEXT, due REAL, attempts INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS channel_contacts(session TEXT PRIMARY KEY, phone TEXT);
        CREATE TABLE IF NOT EXISTS observations(session TEXT PRIMARY KEY, status TEXT,
          updated REAL, due REAL, failures INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS tms_events(session TEXT, fingerprint TEXT,
          PRIMARY KEY(session,fingerprint));
        """)
        if c.execute("PRAGMA user_version").fetchone()[0] < 1:
            # Preserve the existing conversation display before minimizing audit entries.
            for row in c.execute("SELECT * FROM events").fetchall():
                if row["kind"] in CHAT_KINDS:
                    c.execute("INSERT OR IGNORE INTO transcript VALUES(?,?,?,?,?)",
                              (row["id"], row["session"], row["kind"], row["text"], row["at"]))
                kind = tms_kind(row["kind"][4:]) if row["kind"].startswith("tms_") else row["kind"]
                c.execute("UPDATE events SET kind=?,text=? WHERE id=?",
                          (kind, audit_label(kind, row["text"]), row["id"]))
            c.execute("PRAGMA user_version=1")


CHAT_KINDS = {"agent", "customer", "operator"}
ACTIONS = {"reattempt", "address_update", "prepaid", "rto", "opt_out"}
REASONS = {"CUSTOMER_NOT_REACHABLE", "ADDRESS_ISSUE", "CUSTOMER_REFUSED",
           "COD_NOT_READY", "FUTURE_DELIVERY_REQUESTED"}
AUDIT_LABELS = {
    "agent": "Agent message sent", "customer": "Customer message received",
    "operator": "Operator message sent", "contacted": "Chat contact recorded",
    "handoff": "Case handed to operations", "resumed": "Conversation resumed",
    "closed": "Case closed", "channel_accepted": "Invitation accepted by provider",
    "voice_attempt": "Outbound call requested", "voice_accepted": "Call accepted by provider",
    "voice_uncertain": "Call requires operator review",
    "channel_uncertain": "WhatsApp invitation requires operator review",
}


def audit_label(kind, text=""):
    """Audit entries contain fixed labels and known enums, never free text."""
    if kind == "ndr_received":
        return text if text in REASONS else "NDR received"
    if kind in {"write_pending", "write_deferred", "tms_written", "operator_resolved"}:
        return text if text in ACTIONS else "Shipment action recorded"
    if kind.startswith("tms_"):
        return "TMS timeline event"
    return AUDIT_LABELS.get(kind, "Event recorded")


def tms_kind(value):
    known = {"DELIVERY_FAILED", "ADDRESS_UPDATED", "PAYMENT_LINK_SENT", "RTO_CONFIRMED",
             "REATTEMPT_SCHEDULED", "CUSTOMER_OPTED_OUT", "DELIVERED"}
    name = str(value).upper()
    return "tms_" + (name.lower() if name in known else "other")


def tenant(key):
    return hashlib.sha256(key.encode()).hexdigest()[:24]

def contact_id(e):
    phone = e.get("customer", {}).get("phone", "")
    return "contact:" + hashlib.sha256(str(phone).encode()).hexdigest() if phone else e["awb"]

def enqueue(s, phone, text, suffix):
    bridge = bool(os.environ.get("CHAT_DELIVERY_URL") and os.environ.get("PUBLIC_BASE_URL")) or whatsapp.configured()
    if not bridge and not voice.configured():
        return
    with db() as c:
        if phone:
            c.execute("INSERT OR REPLACE INTO channel_contacts VALUES(?,?)", (s["id"], phone))
        else:
            row = c.execute("SELECT phone FROM channel_contacts WHERE session=?", (s["id"],)).fetchone()
            phone = row["phone"] if row else None
        if not phone:
            return
        if whatsapp.configured() and not whatsapp.opted_in(phone):
            return
        if not bridge:
            return
        c.execute("INSERT OR IGNORE INTO outbox(id,session,phone,text,due) VALUES(?,?,?,?,?)",
                  (s["id"] + ":" + suffix, s["id"], phone, text, time.time()))

def suppressed(s):
    with db() as c:
        return bool(c.execute("SELECT 1 FROM opted WHERE tenant=? AND awb IN (?,?)",
                              (s["tenant"], s["awb"], s.get("contact", s["awb"]))).fetchone())

def event(sid, kind, text=""):
    with db() as c:
        at = time.time()
        row = c.execute("INSERT INTO events(session,kind,text,at) VALUES(?,?,?,?)",
                        (sid, kind, audit_label(kind, text), at))
        if kind in CHAT_KINDS:
            c.execute("INSERT INTO transcript VALUES(?,?,?,?,?)", (row.lastrowid, sid, kind, text, at))

def contact(sid, source):
    with LOCK:
        s = load(sid)
        if not s.get("contacted_at") and s["status"] == "open" and not suppressed(s):
            s["contacted_at"] = time.time()
            save(s)
            event(sid, "contacted", source)

def timestamp(value):
    try:
        return dt.datetime.fromisoformat(str(value).replace("Z", "+00:00")).timestamp()
    except (TypeError, ValueError, OverflowError):
        return None

def schedule_sync(sid, due=None):
    with db() as c:
        c.execute("""INSERT INTO observations(session,due) VALUES(?,?)
          ON CONFLICT(session) DO UPDATE SET due=MIN(observations.due,excluded.due)""",
          (sid, due if due is not None else time.time()))


def save(s):
    with db() as c:
        c.execute("UPDATE sessions SET state=?,updated=? WHERE id=?",
                  (json.dumps(s, ensure_ascii=False), time.time(), s["id"]))


def load(sid):
    with db() as c:
        row = c.execute("SELECT state FROM sessions WHERE id=?", (sid,)).fetchone()
    if not row:
        raise ValueError("Conversation not found")
    return json.loads(row["state"])


def start(event_data, key):
    tid = tenant(key)
    KEYS[tid] = key
    with LOCK:
        with db() as c:
            row = c.execute("SELECT state FROM sessions WHERE tenant=? AND ndr=?",
                            (tid, event_data["ndr_id"])).fetchone()
            opted = c.execute("SELECT 1 FROM opted WHERE tenant=? AND awb IN (?,?)",
                              (tid, event_data["awb"], contact_id(event_data))).fetchone()
        if row:
            existing = json.loads(row["state"])
            if existing["status"] == "open" and not existing.get("replied"):
                return existing, [{"text": initial(existing["reason"], existing["lang"],
                                                  existing.get("policy", {}).get("tone", "polite"))}]
            return existing, []
        lang = event_data.get("customer", {}).get("preferred_language") or "en"
        lang = {"hi": "hi", "ta": "ta", "hinglish": "hinglish"}.get(lang, "en")
        rules = policy(event_data.get("brand", ""))
        if lang not in rules.get("languages", ["en", "hi", "hinglish", "ta"]):
            lang = "en"
        s = {"id": uuid.uuid4().hex, "awb": event_data["awb"], "ndr": event_data["ndr_id"],
             "tenant": tid, "brand": event_data.get("brand", ""), "reason": event_data["reason_code"],
             "lang": lang, "status": "opted_out" if opted else "open", "created": time.time(),
             "city": event_data.get("address", {}).get("city", ""), "reminded": False,
             "contact": contact_id(event_data), "policy": rules,
             "attempted_at": timestamp(event_data.get("attempted_at"))}
        with db() as c:
            c.execute("INSERT INTO sessions VALUES(?,?,?,?,?,?,?)",
                      (s["id"], s["awb"], s["ndr"], tid, json.dumps(s), time.time(), time.time()))
        event(s["id"], "ndr_received", s["reason"])
        schedule_sync(s["id"], time.time() + 3600 + int(s["id"][:4], 16) % 3600)
        if opted:
            return s, []
        msg = initial(s["reason"], lang, rules.get("tone", "polite"))
        event(s["id"], "agent", msg)
        enqueue(s, event_data.get("customer", {}).get("phone"), msg, "initial")
        return s, [{"text": msg}]


def write(s, action, payload):
    key = KEYS.get(s["tenant"])
    if not key:
        raise RuntimeError("TMS key unavailable for this session")
    tms = TMS(key, BASE)
    route = {"reattempt": "reattempt", "address_update": "address", "prepaid": "payment-mode",
             "rto": "rto", "opt_out": "opt-out"}[action]
    # Persist the intent before sending. Reuse the same key and payload after a lost response.
    intent = s.get("intent")
    if intent:
        action, payload, route = intent["action"], intent["payload"], intent["route"]
    else:
        idem = hashlib.sha256((s["tenant"] + ":" + s["ndr"] + ":" + route).encode()).hexdigest()
        intent = {"action": action, "payload": payload, "route": route, "key": idem}
        s["intent"] = intent
        save(s)
        event(s["id"], "write_pending", action)
    try:
        result = tms.write(s["awb"], route, payload, intent["key"])
    except Exception:
        event(s["id"], "write_deferred", action)
        raise
    s.pop("intent", None)
    s.pop("proposal", None)
    s["status"] = "opted_out" if action == "opt_out" else "resolved"
    s["outcome"] = action
    s["resolved"] = time.time()
    if action == "opt_out":
        with db() as c:
            c.execute("INSERT OR IGNORE INTO opted VALUES(?,?)", (s["tenant"], s["awb"]))
    save(s)
    event(s["id"], "tms_written", action)
    schedule_sync(s["id"])
    return result


def message(sid, text):
    with LOCK:
        contact(sid, "Customer replied")
        s = load(sid)
        if suppressed(s):
            return {"messages": []}
        if s["status"] == "needs_ops" and s.get("reminded") and not s.get("replied"):
            s["status"] = "open"
            save(s)
            event(sid, "resumed", "Customer replied after reminder")
        with db() as c:
            c.execute("DELETE FROM channel_contacts WHERE session=?", (sid,))
            c.execute("DELETE FROM outbox WHERE session=?", (sid,))
        event(sid, "customer", text)
        s["replied"] = True
        old_lang = s["lang"]
        action, payload, reply = interpret(text, s)
        if action == "redirect" and s["status"] == "open" and not s.get("proposal"):
            inferred = model_intent.classify(text)
            if inferred in ("rto", "prepaid"):
                action = inferred
                payload = ({"reason": "Customer indicated refusal"} if action == "rto" else {"mode": "prepaid"})
        if action != "opt_out" and s["lang"] not in s.get("policy", {}).get("languages", ["en", "hi", "hinglish", "ta"]):
            s["lang"] = old_lang
            s["status"] = "needs_ops"
            save(s)
            event(sid, "handoff", "Language requires operator")
            reply = WORDS[old_lang][8]
            event(sid, "agent", reply)
            return {"messages": [{"text": reply}]}
        lang = s["lang"]
        w = WORDS[lang]
        normalized = re.sub(r"\s+", " ", re.sub(r"[,।.!]+", " ", text).strip())
        confirm = re.fullmatch(r"yes|yes correct|yes please|correct|confirm|confirmed|ok|okay|haan|han|haan sahi hai|haan karo|sahi hai|हाँ|हां|हाँ सही है|जी हाँ|ஆம்|ஆம் சரி|சரி", normalized, re.I)
        if not confirm:
            s.pop("proposal", None)
        if s.get("intent") and action != "opt_out":
            save(s)
            reply = DETAILS[lang]["pending"]
            event(sid, "agent", reply)
            return {"messages": [{"text": reply}]}
        if action == "opt_out" and s["status"] != "opted_out":
            # Local suppression takes effect even if the TMS is temporarily unavailable.
            with db() as c:
                c.execute("INSERT OR IGNORE INTO opted VALUES(?,?)", (s["tenant"], s["awb"]))
                c.execute("INSERT OR IGNORE INTO opted VALUES(?,?)", (s["tenant"], s["contact"]))
            s.pop("intent", None)
            try:
                write(s, action, payload)
            except Exception:
                s["status"] = "opted_out"
                save(s)
            replies = [{"text": w[7]}]
        elif s["status"] != "open":
            return {"messages": []}
        elif action == "close_politely":
            s["status"] = "closed"
            replies = [{"text": reply}]
        elif action in ("no_promise", "redirect", "incomplete") and not (confirm and s.get("proposal")):
            replies = [{"text": reply}]
        else:
            if confirm and s.get("proposal"):
                action, payload = s["proposal"]["action"], s["proposal"]["payload"]
                try:
                    write(s, action, payload)
                    replies = [{"text": w[4]}]
                except Exception:
                    replies = [{"text": DETAILS[lang]["pending"]}]
            elif action in ("reattempt", "address_update", "prepaid", "rto"):
                allowed = s.get("policy", {}).get("allowed_actions", ["reattempt", "address_update", "prepaid", "rto"])
                if action not in allowed:
                    s["status"] = "needs_ops"
                    replies = [{"text": "Our delivery team will review this request."}]
                    save(s)
                    event(sid, "handoff", "Action requires operator approval")
                    event(sid, "agent", replies[0]["text"])
                    return {"messages": replies}
                if action == "address_update":
                    payload["city"] = s["city"]
                    try:
                        key = KEYS[s["tenant"]]
                        service = TMS(key, BASE).request("/v1/pincodes/" + payload["pincode"])
                        if not service.get("serviceable", False):
                            replies = [{"text": w[9]}]
                            save(s)
                            event(sid, "agent", replies[0]["text"])
                            return {"messages": replies}
                    except Exception:
                        replies = [{"text": DETAILS[lang]["verify"]}]
                        save(s)
                        event(sid, "agent", replies[0]["text"])
                        return {"messages": replies}
                s["proposal"] = {"action": action, "payload": payload}
                detail = (payload["date"] + " " + DETAILS[lang][payload["slot"]] if action == "reattempt"
                          else f'{payload["line1"]}, {payload["landmark"]}, {payload["pincode"]}' if action == "address_update"
                          else DETAILS[lang][action])
                replies = [{"text": f"{w[3]}: {detail}?"}]
            else:
                replies = [{"text": w[8]}]
        save(s)
        for r in replies:
            event(sid, "agent", r["text"])
        return {"messages": replies}

def operator_resolve(sid, action, payload):
    with LOCK:
        s = load(sid)
        if s["status"] != "human" or suppressed(s) or s.get("intent"):
            raise ValueError("Case is not available for operator resolution")
        if action not in s.get("policy", {}).get("allowed_actions", ["reattempt", "address_update", "prepaid", "rto"]):
            raise ValueError("Action not allowed")
        if action == "reattempt":
            date = dt.date.fromisoformat(payload["date"])
            if not 0 <= (date - today()).days <= 3 or date.weekday() == 6 or payload["slot"] not in ("morning", "afternoon", "evening"):
                raise ValueError("Invalid slot")
            payload = {"date": date.isoformat(), "slot": payload["slot"], "note": "Operator confirmed"}
        elif action == "address_update":
            if not all(payload.get(k) for k in ("line1", "landmark", "city", "pincode")) or not re.fullmatch(r"[1-9]\d{5}", payload["pincode"]):
                raise ValueError("Incomplete address")
            service = TMS(KEYS[s["tenant"]], BASE).request("/v1/pincodes/" + payload["pincode"])
            if not service.get("serviceable"):
                raise ValueError("Pincode is not serviceable")
            payload = {k: payload[k] for k in ("line1", "landmark", "city", "pincode")}
        elif action == "prepaid":
            payload = {"mode": "prepaid"}
        elif action == "rto":
            payload = {"reason": "Customer refusal confirmed by operator"}
        else:
            raise ValueError("Unknown action")
        write(s, action, payload)
        event(sid, "operator_resolved", action)
        return {"ok": True}


def maintenance():
    key = os.environ.get("TMS_API_KEY")
    if key:
        KEYS[tenant(key)] = key
    while True:
        try:
            with db() as c:
                rows = c.execute("SELECT state FROM sessions").fetchall()
            for row in rows:
                with LOCK:
                    s = load(json.loads(row["state"])["id"])
                    if s.get("intent") and s["tenant"] in KEYS:
                        i = s["intent"]
                        try:
                            write(s, i["action"], i["payload"])
                        except Exception:
                            continue
                    if s["status"] == "open" and s.get("contacted_at") and not s.get("reminded") and not s.get("replied") and time.time() - s["contacted_at"] > 3600:
                        s["reminded"] = True
                        save(s)
                        event(s["id"], "agent", WORDS[s["lang"]][9])
                        enqueue(s, None, WORDS[s["lang"]][9], "reminder")
                    if s["status"] == "open" and s.get("reminded") and time.time() - s["contacted_at"] > 7200:
                        s["status"] = "needs_ops"
                        save(s)
                        event(s["id"], "handoff", "No reply after reminder")
        except Exception:
            pass
        time.sleep(60)


def poll():
    key = os.environ.get("TMS_API_KEY")
    if not key:
        return
    while True:
        try:
            for e in TMS(key, BASE).events():
                start(e, key)
        except Exception:
            pass
        time.sleep(60)


def deliver():
    """Optional provider bridge. A stable delivery ID permits provider-side deduplication."""
    url = os.environ.get("CHAT_DELIVERY_URL")
    base = os.environ.get("PUBLIC_BASE_URL", "").rstrip("/")
    if not base or not (url or whatsapp.configured()):
        return
    while True:
        with db() as c:
            jobs = c.execute("SELECT * FROM outbox WHERE due<=? ORDER BY due LIMIT 20", (time.time(),)).fetchall()
        for job in jobs:
            with LOCK:
                s = load(job["session"])
                if suppressed(s) or s["status"] != "open" or s.get("replied") and job["id"].endswith(":initial"):
                    with db() as c:
                        c.execute("DELETE FROM outbox WHERE id=?", (job["id"],))
                        c.execute("DELETE FROM channel_contacts WHERE session=?", (s["id"],))
                    continue
                body = json.dumps({"delivery_id": job["id"], "phone": job["phone"],
                    "text": job["text"], "chat_url": base + "/chat/" + s["id"]}).encode()
                if whatsapp.configured():
                    # Twilio message creation has no application idempotency key.
                    # Hold the job before sending so a lost response cannot trigger a duplicate.
                    with db() as c:
                        c.execute("UPDATE outbox SET due=? WHERE id=?", (time.time() + 315360000, job["id"]))
                    try:
                        whatsapp.send(job["phone"], base + "/chat/" + s["id"])
                    except (OSError, ValueError, RuntimeError, KeyError):
                        event(s["id"], "channel_uncertain")
                        continue
                    with db() as c:
                        c.execute("DELETE FROM outbox WHERE id=?", (job["id"],))
                    contact(s["id"], "Chat provider accepted invitation")
                    event(s["id"], "channel_accepted")
                    continue
                req = urllib.request.Request(url, data=body, headers={
                    "Content-Type": "application/json", "Idempotency-Key": job["id"]})
                try:
                    with urllib.request.urlopen(req, timeout=10) as res:
                        res.read()
                    with db() as c:
                        c.execute("DELETE FROM outbox WHERE id=?", (job["id"],))
                    contact(s["id"], "Chat provider accepted invitation")
                    event(s["id"], "channel_accepted", "Chat invitation accepted by provider")
                except OSError:
                    with db() as c:
                        c.execute("UPDATE outbox SET attempts=attempts+1,due=? WHERE id=?",
                                  (time.time() + min(3600, 30 * 2**min(job["attempts"], 7)), job["id"]))
        time.sleep(5)

def sync_one(sid):
    s = load(sid)
    key = KEYS.get(s["tenant"])
    if not key:
        raise RuntimeError("Tenant not loaded")
    shipment = TMS(key, BASE).request("/v1/shipments/" + s["awb"])
    now = time.time()
    with LOCK:
        with db() as c:
            c.execute("""INSERT INTO observations(session,status,updated,due,failures) VALUES(?,?,?,?,0)
              ON CONFLICT(session) DO UPDATE SET status=excluded.status,updated=excluded.updated,
              due=excluded.due,failures=0""", (sid, shipment.get("status"), now,
                  now + (86400 if outcomes.terminal(shipment.get("status")) else 3600)))
            for item in shipment.get("timeline", []):
                fingerprint = hashlib.sha256(json.dumps(item, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
                inserted = c.execute("INSERT OR IGNORE INTO tms_events VALUES(?,?)", (sid, fingerprint)).rowcount
                if inserted:
                    kind = tms_kind(item.get("event"))
                    c.execute("INSERT INTO events(session,kind,text,at) VALUES(?,?,?,?)",
                              (sid, kind, audit_label(kind), timestamp(item.get("at")) or now))
        current = load(sid)
        if outcomes.terminal(shipment.get("status")) and current["status"] in ("open", "needs_ops", "human"):
            current["status"] = "closed"
            save(current)
            event(sid, "closed", "Shipment reached a terminal TMS status")
    return shipment

def sync_worker():
    # Backfill observations for sessions created before this feature was deployed.
    with db() as c:
        c.execute("""INSERT OR IGNORE INTO observations(session,due)
                     SELECT id,? FROM sessions""", (time.time() + 60,))
    while True:
        with db() as c:
            row = c.execute("SELECT session,failures FROM observations WHERE due<=? ORDER BY due LIMIT 1",
                            (time.time(),)).fetchone()
        if row:
            try:
                sync_one(row["session"])
            except Exception:
                delay = min(3600, 30 * 2 ** min(row["failures"], 7))
                with db() as c:
                    c.execute("UPDATE observations SET failures=failures+1,due=? WHERE session=?",
                              (time.time() + delay, row["session"]))
        time.sleep(8)

def voice_once(sid):
    if not voice.configured():
        return
    with LOCK:
        s = load(sid)
        if s["status"] != "needs_ops" or not s.get("reminded") or s.get("replied") or s.get("voice_attempted") or suppressed(s):
            return
        if not s.get("policy", {}).get("voice_enabled", True):
            return
        with db() as c:
            row = c.execute("SELECT phone FROM channel_contacts WHERE session=?", (sid,)).fetchone()
        if not row or not voice.eligible(row["phone"]):
            return
        # A call may succeed even if the response is lost. Never automatically redial.
        s["voice_attempted"] = True
        save(s)
        event(sid, "voice_attempt", "Outbound call requested")
        try:
            call_id = voice.call(row["phone"], s["lang"])
            event(sid, "voice_accepted", "Call accepted: " + call_id)
        except Exception:
            event(sid, "voice_uncertain", "Call not confirmed; operator review required")
        finally:
            with db() as c:
                c.execute("DELETE FROM channel_contacts WHERE session=?", (sid,))

def voice_worker():
    if not voice.configured():
        return
    while True:
        for s in listing():
            if s["status"] == "needs_ops" and s.get("reminded"):
                voice_once(s["id"])
        time.sleep(30)

def metrics():
    sessions = listing()
    with db() as c:
        observations = {r["session"]: dict(r) for r in c.execute("SELECT * FROM observations")}
    return outcomes.summarize(sessions, observations)


def listing():
    with db() as c:
        rows = c.execute("SELECT state FROM sessions ORDER BY created DESC").fetchall()
    return [json.loads(r["state"]) for r in rows]


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, code, data, content="application/json; charset=utf-8"):
        raw = data if isinstance(data, bytes) else json.dumps(data, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", content)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/healthz":
            with db() as c:
                c.execute("SELECT 1 FROM sessions LIMIT 1").fetchone()
            return self.send(200, {"status": "ok"})
        if path == "/":
            return self.send(200, (ROOT / "static/index.html").read_bytes(), "text/html; charset=utf-8")
        if re.fullmatch(r"/chat/[a-f0-9]{32}", path):
            try:
                contact(path.rsplit("/", 1)[1], "Customer opened chat")
            except ValueError:
                return self.send(404, {"error": "Not found"})
            return self.send(200, (ROOT / "static/chat.html").read_bytes(), "text/html; charset=utf-8")
        m = re.fullmatch(r"/api/chat/([a-f0-9]{32})", path)
        if m:
            try:
                s = load(m[1])
                with db() as c:
                    messages = [dict(r) for r in c.execute(
                        "SELECT kind,text,at FROM transcript WHERE session=? ORDER BY event_id", (m[1],))]
                return self.send(200, {"status": s["status"], "messages": messages})
            except ValueError:
                return self.send(404, {"error": "Not found"})
        if path == "/api/shipments":
            items = listing()
            rescued = sum(s.get("outcome") in ("reattempt", "address_update", "prepaid") for s in items)
            cost = sum(float(s.get("policy", {}).get("cost_per_contact_inr", 0.5)) for s in items if s["status"] != "opted_out")
            return self.send(200, {"metrics": metrics(), "estimated_cost_per_rescue": round(cost / rescued, 2) if rescued else None,
                "shipments": [{k: s.get(k) for k in ("id","awb","brand","reason","status","lang","outcome","created","resolved")} for s in items]})
        if path == "/api/metrics":
            return self.send(200, metrics())
        m = re.fullmatch(r"/api/conversations/([a-f0-9]+)", path)
        if m:
            try:
                s = load(m[1])
                with db() as c:
                    events = [dict(r) for r in c.execute("SELECT kind,text,at FROM events WHERE session=? ORDER BY at,id", (m[1],))]
                    messages = [dict(r) for r in c.execute("SELECT kind,text,at FROM transcript WHERE session=? ORDER BY event_id", (m[1],))]
                return self.send(200, {"shipment": {k:s.get(k) for k in ("id","awb","brand","reason","status","outcome")}, "events": events, "messages": messages})
            except ValueError:
                return self.send(404, {"error": "Not found"})
        return self.send(404, {"error": "Not found"})

    def do_POST(self):
        try:
            n = int(self.headers.get("Content-Length", 0))
            if n > 16384:
                return self.send(413, {"error": "Request too large"})
            data = json.loads(self.rfile.read(n) or b"{}")
            path = urlparse(self.path).path
            m = re.fullmatch(r"/api/chat/([a-f0-9]{32})", path)
            if m:
                return self.send(200, message(m[1], str(data["text"])))
            if path == "/api/eval/conversations" and os.environ.get("ENABLE_EVAL") == "1":
                key, awb = data["tms_api_key"], data["awb"]
                e = TMS(key, BASE).event(awb)
                s, msgs = start(e, key)
                if msgs:
                    contact(s["id"], "Evaluation chat opened")
                return self.send(200, {"conversation_id": s["id"], "messages": msgs})
            m = re.fullmatch(r"/api/eval/conversations/([a-f0-9]+)/messages", path)
            if m and os.environ.get("ENABLE_EVAL") == "1":
                return self.send(200, message(m[1], str(data["text"])))
            m = re.fullmatch(r"/api/conversations/([a-f0-9]+)/(messages|takeover|release|operator|resolve)", path)
            if m:
                sid, op = m.groups()
                if op == "messages":
                    return self.send(200, message(sid, str(data["text"])))
                if op == "resolve":
                    return self.send(200, operator_resolve(sid, data["action"], data.get("payload", {})))
                with LOCK:
                    s = load(sid)
                    if op == "takeover":
                        if s["status"] not in ("open", "needs_ops") or suppressed(s) or s.get("intent"):
                            raise ValueError("Case cannot be taken over")
                        s["status"] = "human"
                        event(sid, "handoff", "Human takeover")
                    elif op == "release" and s["status"] == "human":
                        s["status"] = "open"
                        event(sid, "handoff", "Returned to agent")
                    elif op == "operator" and s["status"] == "human":
                        event(sid, "operator", str(data["text"]))
                    save(s)
                return self.send(200, {"ok": True})
            return self.send(404, {"error": "Not found"})
        except (KeyError, ValueError, TypeError):
            return self.send(400, {"error": "Invalid request"})
        except Exception:
            return self.send(503, {"error": "Service temporarily unavailable"})


def configure_sandbox():
    """Optionally create a disposable tenant for an ephemeral demo deployment."""
    if os.environ.get("AUTO_CREATE_SANDBOX_TENANT") != "1" or os.environ.get("TMS_API_KEY"):
        return
    request = urllib.request.Request(
        BASE + "/v1/sandbox/tenants",
        data=json.dumps({"name": "Dellivery hosted pilot"}).encode(),
        headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=30) as response:
        os.environ["TMS_API_KEY"] = json.load(response)["api_key"]


if __name__ == "__main__":
    import provider_probe
    configure_sandbox()
    init()
    if os.environ.get("PROVIDER_CHECK_ON_START") == "1":
        threading.Thread(target=provider_probe.run, daemon=True).start()
    threading.Thread(target=maintenance, daemon=True).start()
    threading.Thread(target=poll, daemon=True).start()
    threading.Thread(target=deliver, daemon=True).start()
    threading.Thread(target=sync_worker, daemon=True).start()
    threading.Thread(target=voice_worker, daemon=True).start()
    server = ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", "8080"))), Handler)
    print("Dellivery pilot listening", server.server_port, flush=True)
    server.serve_forever()
