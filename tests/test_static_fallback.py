import sys
import unittest
import urllib.error
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_static_fallback import BASE, check

ROBOTS = ("User-agent: *\nAllow: /\nSitemap: " + BASE + "sitemap.xml\n").encode()
class FallbackTests(unittest.TestCase):
    def test_exact_two_reads(self):
        calls = []
        def read(url):
            calls.append(url)
            return ROBOTS if url.endswith("robots.txt") else b'["artist-one","artist-two"]'
        self.assertEqual(check(read)["state"], "reachable")
        self.assertEqual(calls, [BASE+"robots.txt", BASE+"data/artists.json"])
    def test_bad_catalogue(self):
        for body in (b"[]", b'["same","same"]', b'["bad id"]', b'{"a":1}', b"<html>"):
            with self.subTest(body=body):
                self.assertEqual(check(lambda u: ROBOTS if u.endswith("robots.txt") else body)["state"], "local_anomaly")
    def test_missing_robots_marker(self):
        self.assertEqual(check(lambda u: b"User-agent: *" if u.endswith("robots.txt") else b'["valid"]')["state"], "local_anomaly")
    def test_unreachable_is_not_outage(self):
        def read(url):
            if url.endswith("robots.txt"):
                return ROBOTS
            raise urllib.error.URLError("timeout")
        self.assertEqual(check(read)["state"], "indeterminate")
    def test_http_error_is_local(self):
        def read(url):
            raise urllib.error.HTTPError(url,503,"unavailable",{},None)
        self.assertEqual(check(read)["state"], "local_anomaly")

if __name__ == "__main__":
    unittest.main()
