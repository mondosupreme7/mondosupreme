"""Tests for the monthly seed-link check. Uses a local HTTP server, no internet."""

import json
import os
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, os.path.dirname(__file__))
import planting_link_check as plc  # noqa: E402

PAGES = {
    "/products/ok/": (200, "<html><body><h1>Arugula</h1><p>In stock</p>"
                          "<div hidden>Notify me when back in stock.</div></body></html>"),
    "/products/gone/": (404, "not found"),
    "/products/old/": (410, "gone"),
    "/products/home/": (302, "/"),
    "/products/search/": (302, "/search?q=arugula"),
    "/products/moved/": (302, "/products/ok/"),
    "/products/sold/": (200, "<html><body><p>Sold out</p></body></html>"),
    "/products/schema/": (200, '<script type="application/ld+json">{"availability":"http://schema.org/OutOfStock"}</script><p>Notify</p>'),
    "/products/css/": (200, "<style>.x{--label:'Sold out'}</style><p>Add to cart</p>"),
    "/products/blocked/": (403, "forbidden"),
    "/products/limited/": (429, "slow down"),
    "/": (200, "home"),
    "/search": (200, "results"),
}


class Handler(BaseHTTPRequestHandler):
    def _serve(self):
        path = self.path.split("?")[0]
        status, body = PAGES.get(path, (404, "missing"))
        if status == 302:
            self.send_response(302)
            self.send_header("Location", body)
            self.end_headers()
            return
        data = body.encode()
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    do_GET = _serve
    do_HEAD = _serve

    def log_message(self, *args):
        pass


class LinkCheck(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def kind(self, path):
        return plc.check(self.base + path)

    def test_ok(self):
        self.assertEqual(self.kind("/products/ok/")["kind"], "ok")
        self.assertEqual(self.kind("/products/moved/")["kind"], "ok")
        self.assertEqual(self.kind("/products/css/")["kind"], "ok")

    def test_broken_codes(self):
        self.assertEqual(self.kind("/products/gone/")["kind"], "broken")
        self.assertEqual(self.kind("/products/old/")["status"], 410)

    def test_redirect_home_or_search_is_broken(self):
        r = self.kind("/products/home/")
        self.assertEqual(r["kind"], "broken")
        self.assertIn("homepage", r["reason"])
        r = self.kind("/products/search/")
        self.assertEqual(r["kind"], "broken")
        self.assertIn("search", r["reason"])

    def test_out_of_stock(self):
        self.assertEqual(self.kind("/products/sold/")["kind"], "outOfStock")
        self.assertEqual(self.kind("/products/schema/")["kind"], "outOfStock")

    def test_blocked_is_unverified(self):
        self.assertEqual(self.kind("/products/blocked/")["kind"], "unverified")
        self.assertEqual(self.kind("/products/limited/")["kind"], "unverified")

    def test_dns_failure_is_broken(self):
        def dns(url, method):
            return "DNS failure (no such host)", url, ""
        original = plc._request
        plc._request = dns
        try:
            self.assertEqual(plc.check("https://nope.invalid/x")["kind"], "broken")
            plc._request = lambda url, method: ("timeout", url, "")
            self.assertEqual(plc.check("https://slow.example/x")["kind"], "unverified")
        finally:
            plc._request = original

    def test_collect_and_state_shape(self):
        plants = {"crops": [
            {"name": "Arugula", "seed": {"variety": "Roquette", "url": self.base + "/products/ok/"}},
            {"name": "Kale", "seed": {"variety": "Vates", "url": self.base + "/products/gone/"}},
            {"name": "Beet", "seed": {"variety": "Detroit", "url": self.base + "/products/sold/"}},
            {"name": "Pea", "seed": {"variety": "Wando", "url": self.base + "/products/blocked/"}},
            {"name": "No seed"},
        ], "sources": [{"title": "Guide", "url": self.base + "/products/gone/"}]}
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "plants.json"
            src.write_text(json.dumps(plants))
            rows = plc.collect(src)
            self.assertEqual(len(rows), 4)
            state = plc.build(rows, pause=0)
        self.assertEqual(state["total"], 4)
        self.assertEqual(state["brokenCount"], 2)
        self.assertEqual([b["plant"] for b in state["broken"]], ["Kale", "Beet"])
        self.assertEqual(state["broken"][0]["variety"], "Vates")
        self.assertTrue(state["broken"][1]["reason"].startswith("out of stock"))
        self.assertEqual(state["unverified"], [{"plant": "Pea", "url": self.base + "/products/blocked/", "status": 403}])
        self.assertEqual(set(state), {"schemaVersion", "checkedAt", "total", "brokenCount", "broken", "unverified"})

    def test_checked_at_kept_when_unchanged(self):
        new = {"schemaVersion": 1, "checkedAt": "new", "total": 1, "brokenCount": 0, "broken": [], "unverified": []}
        old = dict(new, checkedAt="old")
        self.assertEqual(plc.keep_checked_at(dict(new), old)["checkedAt"], "old")
        self.assertEqual(plc.keep_checked_at(dict(new, total=2), old)["checkedAt"], "new")

    def test_repo_plants_have_seed_links(self):
        self.assertGreater(len(plc.collect(plc.PLANTS)), 0)


if __name__ == "__main__":
    unittest.main()
