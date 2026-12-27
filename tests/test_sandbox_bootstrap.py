import io
import os
import unittest
from unittest.mock import patch

import app


class SandboxBootstrapTests(unittest.TestCase):
    def test_disabled_by_default(self):
        with patch.dict(os.environ, {}, clear=True), patch("urllib.request.urlopen") as request:
            app.configure_sandbox()
            request.assert_not_called()

    def test_disposable_tenant_created_when_requested(self):
        with patch.dict(os.environ, {"AUTO_CREATE_SANDBOX_TENANT": "1"}, clear=True), \
             patch("urllib.request.urlopen", return_value=io.BytesIO(b'{"api_key":"test-key"}')) as request:
            app.configure_sandbox()
            self.assertEqual(os.environ["TMS_API_KEY"], "test-key")
            request.assert_called_once()

    def test_existing_key_is_reused(self):
        with patch.dict(os.environ, {"AUTO_CREATE_SANDBOX_TENANT": "1", "TMS_API_KEY": "existing"}, clear=True), \
             patch("urllib.request.urlopen") as request:
            app.configure_sandbox()
            request.assert_not_called()
