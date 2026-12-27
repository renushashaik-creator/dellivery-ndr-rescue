import io
import json
import os
import unittest
from unittest.mock import patch
import model_intent


class ModelTests(unittest.TestCase):
    def test_minimized_input_and_structured_result(self):
        response = {"output": [{"content": [{"type": "output_text", "text": '{"intent":"rto"}'}]}]}
        captured = []
        def request(req, timeout):
            captured.append(json.loads(req.data))
            return io.BytesIO(json.dumps(response).encode())
        with patch.dict(os.environ, {"MODEL_FALLBACK": "1", "OPENAI_API_KEY": "test"}), \
             patch("model_intent.urllib.request.urlopen", side_effect=request):
            self.assertEqual(model_intent.classify("I never ordered 9876543210 Shanti Apartments 560038"), "rto")
        prompt = captured[0]["input"][1]["content"]
        self.assertNotIn("9876543210", prompt)
        self.assertNotIn("shanti", prompt)
        self.assertNotIn("560038", prompt)
        self.assertIn("[omitted]", prompt)
        self.assertTrue(captured[0]["text"]["format"]["strict"])

    def test_disabled_or_failed_model_falls_back(self):
        with patch.dict(os.environ, {"MODEL_FALLBACK": "0"}):
            self.assertEqual(model_intent.classify("hello"), "other")
        with patch.dict(os.environ, {"MODEL_FALLBACK": "1", "OPENAI_API_KEY": "test"}), \
             patch("model_intent.urllib.request.urlopen", side_effect=OSError()):
            self.assertEqual(model_intent.classify("hello"), "other")
