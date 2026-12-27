import io
import os
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

import provider_probe


class ProviderProbeTests(unittest.TestCase):
    def test_disabled_by_default(self):
        with patch.dict(os.environ, {}, clear=True), patch("urllib.request.urlopen") as request:
            provider_probe.run()
            request.assert_not_called()

    def test_missing_credentials_reported(self):
        output = io.StringIO()
        with patch.dict(os.environ, {"PROVIDER_CHECK_ON_START": "1"}, clear=True), redirect_stdout(output):
            provider_probe.run()
        self.assertIn("OpenAI: not configured", output.getvalue())
        self.assertIn("Twilio: not configured", output.getvalue())
