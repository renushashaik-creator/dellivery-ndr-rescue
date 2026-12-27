"""Start an isolated local demo with a fresh TMS sandbox tenant."""
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from tms import BASE, TMS


def post(url, payload):
    req = urllib.request.Request(url, data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=90) as r:
        return json.load(r)


def main():
    tenant = post(BASE + "/v1/sandbox/tenants", {"name": "Dellivery local demo"})
    key = tenant["api_key"]
    first = next(TMS(key).events())
    port = os.environ.get("PORT", "8080")
    base = "http://127.0.0.1:" + port
    with tempfile.TemporaryDirectory() as folder:
        env = dict(os.environ, TMS_API_KEY=key, ENABLE_EVAL="1", PORT=port,
                   DB_PATH=os.path.join(folder, "demo.sqlite3"), MODEL_FALLBACK="0",
                   VOICE_ENABLED="0", CHAT_DELIVERY_URL="", PUBLIC_BASE_URL="")
        process = subprocess.Popen([sys.executable, "app.py"], env=env, cwd=os.path.dirname(__file__))
        try:
            for _ in range(80):
                try:
                    urllib.request.urlopen(base + "/healthz", timeout=1).close()
                    break
                except OSError:
                    if process.poll() is not None:
                        raise RuntimeError("Demo server stopped")
                    time.sleep(.25)
            else:
                raise RuntimeError("Demo server did not start")
            case = post(base + "/api/eval/conversations", {"awb": first["awb"], "tms_api_key": key})
            if "--check" in sys.argv:
                for path in ("/", "/chat/" + case["conversation_id"], "/healthz"):
                    with urllib.request.urlopen(base + path, timeout=10) as r:
                        if r.status != 200:
                            raise RuntimeError("Demo page unavailable")
                print("Local demo checks passed", flush=True)
                return
            print("Ops console:", base, flush=True)
            print("Customer chat:", base + "/chat/" + case["conversation_id"], flush=True)
            print("Demo uses a temporary database. Press Ctrl+C to stop.", flush=True)
            process.wait()
        except KeyboardInterrupt:
            pass
        finally:
            process.terminate()
            process.wait(timeout=10)


if __name__ == "__main__":
    main()
