import json
import random
import threading
import time
import urllib.error
import urllib.request

BASE = "https://d2fx6o52qv8n2b.cloudfront.net"


class TMS:
    """Sliding-window limiter shared by clients using the same key."""
    _windows = {}
    _lock = threading.Lock()

    def __init__(self, key, base=BASE):
        self.key, self.base = key, base.rstrip("/")

    def throttle(self):
        while True:
            with self._lock:
                now = time.monotonic()
                q = self._windows.setdefault(self.key, [])
                q[:] = [t for t in q if now - t < 60]
                if len(q) < 29:
                    q.append(now)
                    return
                delay = 60 - (now - q[0])
            time.sleep(max(delay, 0.01))

    def request(self, path, body=None, idem=None):
        headers = {"Authorization": "Bearer " + self.key, "Content-Type": "application/json"}
        if idem:
            headers["Idempotency-Key"] = idem
        data = json.dumps(body).encode() if body is not None else None
        for attempt in range(6):
            self.throttle()
            req = urllib.request.Request(self.base + path, data=data, headers=headers)
            try:
                with urllib.request.urlopen(req, timeout=15) as res:
                    return json.load(res)
            except urllib.error.HTTPError as e:
                if e.code != 429 and e.code < 500:
                    raise
                wait = float(e.headers.get("Retry-After", 0) or 0)
                e.close()
            except (OSError, TimeoutError, ValueError):
                wait = 0
            if attempt == 5:
                raise RuntimeError("TMS temporarily unavailable")
            time.sleep(max(wait, min(8, 0.4 * 2**attempt) + random.random() * 0.2))

    def events(self):
        page = 1
        seen = set()
        while page and page not in seen:
            seen.add(page)
            result = self.request(f"/v1/ndr?status=open&page={page}&per_page=50")
            yield from result["data"]
            page = result.get("next_page")

    def event(self, awb):
        from urllib.parse import quote
        result = self.request("/v1/ndr?awb=" + quote(awb, safe=""))
        if not result.get("data"):
            raise ValueError("Shipment not found")
        return result["data"][0]

    def write(self, awb, action, payload, idem):
        return self.request(f"/v1/shipments/{awb}/{action}", payload, idem)
