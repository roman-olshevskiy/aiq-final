"""Opt-in GET-only readiness tests; no chat, reset or paid probe."""
import json
import os
import unittest
import urllib.request


@unittest.skipUnless(os.environ.get("FINAL_RUNTIME_PREFLIGHT") == "1", "explicit runtime opt-in required")
class RuntimePreflight(unittest.TestCase):
    def read(self, base, path):
        request = urllib.request.Request(base.rstrip("/") + path, method="GET")
        token = os.environ.get("STAND_KEY", "")
        if token and base == os.environ.get("SERVICE_URL", "http://localhost:8000"):
            request.add_header("X-Stand-Key", token)
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(request, timeout=15) as response:
            self.assertEqual(response.status, 200)
            return response.read()

    def test_stand_has_real_provider(self):
        health = json.loads(self.read(os.environ.get("SERVICE_URL", "http://localhost:8000"), "/health"))
        self.assertNotIn(health.get("provider"), (None, "mock"))

    def test_business_clock_is_readable(self):
        clock = json.loads(self.read(os.environ.get("SERVICE_URL", "http://localhost:8000"), "/api/_test/clock"))
        self.assertIsInstance(clock, dict)
        self.assertTrue(clock)

    def test_langfuse_web_is_reachable(self):
        self.assertTrue(self.read(os.environ.get("LANGFUSE_URL", "http://localhost:3000"), "/"))


if __name__ == "__main__":
    unittest.main()
