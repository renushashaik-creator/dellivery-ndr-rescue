"""Start the deployed entry point and verify its HTTP surface locally."""
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

with tempfile.TemporaryDirectory() as folder:
    env = dict(os.environ, PORT="18083", ENABLE_EVAL="1", DB_PATH=os.path.join(folder, "smoke.db"))
    for key in ("TMS_API_KEY", "CHAT_DELIVERY_URL", "VOICE_ENABLED"):
        env.pop(key, None)
    process = subprocess.Popen([sys.executable, "app.py"], env=env, stdout=subprocess.DEVNULL)
    try:
        base = "http://127.0.0.1:18083"
        for _ in range(60):
            try:
                with urllib.request.urlopen(base, timeout=1) as r:
                    assert b"Dellivery" in r.read()
                break
            except OSError:
                time.sleep(.25)
        else:
            raise RuntimeError("Pilot failed to start")
        with urllib.request.urlopen(base + "/api/metrics") as r:
            assert json.load(r)["shipments"] == 0
        with urllib.request.urlopen(base + "/healthz") as r:
            assert json.load(r)["status"] == "ok"
        # Exercise the separate transcript and audit surfaces through HTTP.
        import app
        app.DB = env["DB_PATH"]
        case, _ = app.start({"ndr_id": "smoke-ndr", "awb": "smoke-awb",
                             "reason_code": "ADDRESS_ISSUE"}, "smoke-tenant")
        sample = "My name is Example Person, 12 Rose Lane, 9876543210"
        app.event(case["id"], "customer", sample)
        with urllib.request.urlopen(base + "/api/chat/" + case["id"]) as r:
            assert json.load(r)["messages"][-1]["text"] == sample
        with urllib.request.urlopen(base + "/api/conversations/" + case["id"]) as r:
            desk = json.load(r)
            assert desk["messages"][-1]["text"] == sample
            assert sample not in json.dumps(desk["events"])
        req = urllib.request.Request(base + "/api/eval/conversations", data=b"{}",
                                     headers={"Content-Type": "application/json"})
        try:
            urllib.request.urlopen(req)
        except urllib.error.HTTPError as e:
            assert e.code == 400, e.code
            e.close()
        else:
            raise AssertionError("Expected missing input to be rejected")
        print("HTTP smoke checks passed")
    finally:
        process.terminate()
        process.wait(timeout=10)
