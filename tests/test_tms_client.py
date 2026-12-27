import io
import unittest
import urllib.error
from unittest.mock import patch
from tms import TMS


class TMSClientTests(unittest.TestCase):
    def test_rate_window_waits_before_thirtieth_request(self):
        with patch.object(TMS, "_windows", {}), \
             patch("tms.time.monotonic", side_effect=[100.0] * 30 + [160.1]), \
             patch("tms.time.sleep") as sleep:
            client = TMS("rate-test")
            for _ in range(30):
                client.throttle()
            sleep.assert_called_once_with(60.0)

    def test_retry_after_is_respected(self):
        error = urllib.error.HTTPError("http://example.invalid", 429, "rate limited",
                                       {"Retry-After": "2"}, io.BytesIO())
        response = io.BytesIO(b'{"data":[]}')
        with patch.object(TMS, "_windows", {}), \
             patch("tms.urllib.request.urlopen", side_effect=[error, response]), \
             patch("tms.time.sleep") as sleep:
            self.assertEqual(TMS("retry-test").request("/v1/ndr"), {"data": []})
            self.assertGreaterEqual(sleep.call_args.args[0], 2)
