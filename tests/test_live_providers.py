"""Explicit opt-in checks for billed external providers."""
import os
import unittest
from unittest.mock import patch

import model_intent
import voice


class LiveProviderTests(unittest.TestCase):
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
