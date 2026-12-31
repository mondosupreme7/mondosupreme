#!/usr/bin/env python3
"""Homepage summary builder checks. No network."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "build-home-summary.py"


def load_builder():
    spec = importlib.util.spec_from_file_location("build_home_summary", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class HomeSummaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.b = load_builder()

    def test_committed_summary_matches_sources(self):
        res = subprocess.run(["python3", str(SCRIPT), "--check"], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)

    def test_top_pick_prefers_swing_then_rank_then_symbol(self):
        data = {"stocks": [
            {"symbol": "AAA", "price": 1.0, "rankScore": 90},
            {"symbol": "BBB", "price": 2.0, "swingEligible": True, "swingScore": 25, "rankScore": 10},
            {"symbol": "CCC", "price": 3.0, "swingEligible": True, "swingScore": 5, "rankScore": 95},
            {"symbol": "DDD", "price": "4.0", "rankScore": 999},
            {"symbol": "", "price": 5.0, "rankScore": 999},
        ]}
        self.assertEqual(self.b.top_pick(data)["symbol"], "BBB")
        tie = {"stocks": [
            {"symbol": "ZZZ", "price": 1, "score": 7},
            {"symbol": "MMM", "price": 1, "score": 7},
        ]}
        self.assertEqual(self.b.top_pick(tie)["symbol"], "MMM")
        low_swing = {"stocks": [
            {"symbol": "AAA", "price": 1, "rankScore": 3},
            {"symbol": "BBB", "price": 1, "swingEligible": True, "swingScore": 19, "rankScore": 2},
        ]}
        self.assertEqual(self.b.top_pick(low_swing)["symbol"], "AAA")

    def test_stock_keeps_only_rendered_fields(self):
        data = {"fetchedAt": "2026-12-31T18:34:06Z", "stocks": [
            {"symbol": "AAA", "price": 12.5, "dayChange": -1.2, "rankScore": 4, "series": [1, 2, 3]},
        ]}
        self.assertEqual(self.b.build_stock(data), {
            "fetchedAt": "2026-12-31T18:34:06Z",
            "pick": {"symbol": "AAA", "price": 12.5, "dayChange": -1.2},
        })
        self.assertEqual(self.b.build_stock({"fetchedAt": "x", "stocks": []}), {"fetchedAt": "x", "pick": None})
        self.assertEqual(self.b.build_stock({}), {"fetchedAt": None, "pick": None})

    def test_recipes_match_homepage_filter_and_order(self):
        data = {"items": [
            ["a", "Alpha", "Other"],
            ["b", "   ", "Other"],
            ["", "No id"],
            ["c", "Gamma"],
            None,
            ["d"],
        ]}
        self.assertEqual(self.b.recipe_rows(data), [["a", "Alpha"], ["c", "Gamma"]])
        self.assertEqual(self.b.recipe_rows({}), [])

    def test_summary_is_small(self):
        doc = json.loads((ROOT / "home-summary.json").read_text(encoding="utf-8"))
        self.assertIn("stock", doc)
        self.assertIn("recipes", doc)
        size = (ROOT / "home-summary.json").stat().st_size
        index = (ROOT / "recipes" / "collections" / "backyard-chef-index.json").stat().st_size
        self.assertLess(size, index // 2)


if __name__ == "__main__":
    unittest.main()
