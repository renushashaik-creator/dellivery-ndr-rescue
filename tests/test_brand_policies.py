import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import app


class BrandPolicyTests(unittest.TestCase):
    def test_default_and_brand_overrides(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "brands.json"
            path.write_text(json.dumps({
                "default": {"tone": "polite", "languages": ["en", "hi"],
                            "allowed_actions": ["reattempt", "rto"], "cost_per_contact_inr": 0.5},
                "brands": {"Example": {"tone": "concise", "allowed_actions": ["rto"], "voice_enabled": False}}
            }), encoding="utf-8")
            with patch.object(app, "POLICY_FILE", str(path)):
                self.assertEqual(app.policy("Unknown")["tone"], "polite")
                policy = app.policy("Example")
                self.assertEqual(policy["tone"], "concise")
                self.assertEqual(policy["allowed_actions"], ["rto"])
                self.assertEqual(policy["languages"], ["en", "hi"])
                self.assertEqual(policy["cost_per_contact_inr"], 0.5)
                self.assertFalse(policy["voice_enabled"])

    def test_shipped_examples_are_valid(self):
        config = json.loads(Path(__file__).resolve().parents[1].joinpath("brands.json").read_text(encoding="utf-8"))
        for name, policy in config["brands"].items():
            with self.subTest(brand=name):
                self.assertIn(policy["tone"], ("polite", "concise"))
                self.assertTrue(set(policy["languages"]) <= {"en", "hi", "hinglish", "ta"})
                self.assertTrue(set(policy["allowed_actions"]) <= {"reattempt", "address_update", "prepaid", "rto"})
                self.assertGreaterEqual(policy["cost_per_contact_inr"], 0)
