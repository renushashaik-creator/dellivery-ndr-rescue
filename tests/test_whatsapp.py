import json
import os
import unittest
import urllib.parse
from unittest.mock import patch

import whatsapp


class WhatsAppTests(unittest.TestCase):
    def test_template_request_and_opt_in(self):
        env = {"WHATSAPP_ENABLED": "1", "TWILIO_ACCOUNT_SID": "ACtest",
               "TWILIO_AUTH_TOKEN": "test", "TWILIO_WHATSAPP_FROM": "+15550000000",
               "TWILIO_WHATSAPP_CONTENT_SID": "HXtest",
               "WHATSAPP_OPTED_IN_NUMBERS": "+15550000001", "PUBLIC_BASE_URL": "https://example.com"}
        with patch.dict(os.environ, env), patch("urllib.request.urlopen") as request:
            request.return_value.__enter__.return_value.read.return_value = b'{"sid":"SMtest"}'
            request.return_value.__enter__.return_value = __import__("io").BytesIO(b'{"sid":"SMtest"}')
            self.assertEqual(whatsapp.send("+15550000001", "https://example.com/chat/123"), "SMtest")
            sent = request.call_args.args[0]
            fields = urllib.parse.parse_qs(sent.data.decode())
            self.assertEqual(fields["To"], ["whatsapp:+15550000001"])
            self.assertEqual(fields["ContentSid"], ["HXtest"])
            self.assertEqual(json.loads(fields["ContentVariables"][0])["1"], "https://example.com/chat/123")
            with self.assertRaises(ValueError):
                whatsapp.send("+15550000002", "https://example.com/chat/123")
            request.assert_called_once()

    def test_disabled_by_default(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertFalse(whatsapp.configured())
