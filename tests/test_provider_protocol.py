"""Exercise provider HTTP payloads against a local simulated service."""
import json
import os
import threading
import unittest
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest.mock import patch
import model_intent
import voice


class ProviderProtocolTests(unittest.TestCase):
    def test_model_and_voice_http_roundtrips(self):
        received = []

        class Provider(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                body = self.rfile.read(int(self.headers["Content-Length"]))
                received.append((self.path, body))
                result = ({"sid": "CAtest"} if self.path.endswith("/Calls.json") else
                          {"output": [{"content": [{"type": "output_text",
                                                   "text": '{"intent":"prepaid"}'}]}]})
                data = json.dumps(result).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

        server = HTTPServer(("127.0.0.1", 0), Provider)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        original = urllib.request.urlopen
        origin = "http://127.0.0.1:" + str(server.server_port)

        def local(req, timeout):
            path = urllib.parse.urlsplit(req.full_url).path
            return original(urllib.request.Request(origin + path, data=req.data,
                            headers=dict(req.header_items()), method="POST"), timeout=timeout)

        env = {"MODEL_FALLBACK": "1", "OPENAI_API_KEY": "test",
               "VOICE_ENABLED": "1", "TWILIO_ACCOUNT_SID": "ACtest",
               "TWILIO_AUTH_TOKEN": "test", "TWILIO_FROM_NUMBER": "+15550000000"}
        try:
            with patch.dict(os.environ, env), patch("urllib.request.urlopen", side_effect=local):
                self.assertEqual(model_intent.classify("please pay online 9876543210"), "prepaid")
                self.assertEqual(voice.call("9999999999", "hi"), "CAtest")
            self.assertEqual(len(received), 2)
            self.assertNotIn(b"9876543210", received[0][1])
            self.assertIn(b"Twiml=", received[1][1])
        finally:
            server.shutdown()
            thread.join(timeout=5)
            server.server_close()
