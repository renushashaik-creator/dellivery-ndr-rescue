import io
import json
import os
import unittest
import urllib.parse
from unittest.mock import patch
from xml.etree.ElementTree import fromstring
import voice


class VoiceRequestTests(unittest.TestCase):
    def test_twilio_request_without_calling_a_real_number(self):
        env = {"VOICE_ENABLED": "1", "TWILIO_ACCOUNT_SID": "ACexample",
               "TWILIO_AUTH_TOKEN": "test", "TWILIO_FROM_NUMBER": "+15550000000"}
        captured = []
        def request(req, timeout):
            captured.append(req)
            return io.BytesIO(json.dumps({"sid": "CAexample"}).encode())
        with patch.dict(os.environ, env), patch("voice.urllib.request.urlopen", side_effect=request):
            self.assertEqual(voice.call("9999999999", "ta"), "CAexample")
        form = urllib.parse.parse_qs(captured[0].data.decode())
        self.assertEqual(form["To"], ["+919999999999"])
        twiml = fromstring(form["Twiml"][0])
        self.assertEqual(twiml.find("Say").get("language"), "ta-IN")
        self.assertIsNotNone(twiml.find("Hangup"))
