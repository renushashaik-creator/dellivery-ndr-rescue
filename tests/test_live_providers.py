"""Explicit opt-in checks for billed external providers."""
import os
import unittest
from unittest.mock import patch

import model_intent
import voice
import whatsapp


class LiveProviderTests(unittest.TestCase):
    @unittest.skipUnless(os.environ.get("RUN_LIVE_WHATSAPP") == "1",
                         "Set RUN_LIVE_WHATSAPP=1 for a billed WhatsApp invitation")
    def test_whatsapp_invitation(self):
        self.assertTrue(whatsapp.configured(), "Configure the Twilio WhatsApp pilot")
        self.assertTrue(os.environ.get("WHATSAPP_TEST_TO"), "Set a consenting test recipient")
        sid = whatsapp.send(os.environ["WHATSAPP_TEST_TO"],
                            os.environ["PUBLIC_BASE_URL"].rstrip("/") + "/")
        self.assertTrue(sid.startswith("SM"), "Expected a Twilio message SID")

    @unittest.skipUnless(os.environ.get("RUN_LIVE_OPENAI") == "1",
                         "Set RUN_LIVE_OPENAI=1 for a billed model request")
    def test_model_classification(self):
        self.assertTrue(os.environ.get("OPENAI_API_KEY"), "Set OPENAI_API_KEY")
        with patch.dict(os.environ, {"MODEL_FALLBACK": "1"}):
            self.assertEqual(model_intent.classify("Please pay online"), "prepaid")

    @unittest.skipUnless(os.environ.get("RUN_LIVE_VOICE") == "1",
                         "Set RUN_LIVE_VOICE=1 for a billed call to a consenting test number")
    def test_twilio_call(self):
        self.assertTrue(os.environ.get("TWILIO_TEST_TO"), "Set a consenting TWILIO_TEST_TO")
        with patch.dict(os.environ, {"VOICE_ENABLED": "1"}):
            self.assertTrue(voice.configured(), "Set the Twilio account and caller settings")
            sid = voice.call(os.environ["TWILIO_TEST_TO"], "en")
            self.assertTrue(sid.startswith("CA"), "Expected a Twilio call SID")
