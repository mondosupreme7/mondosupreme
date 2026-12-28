#!/usr/bin/env python3
"""Fixture tests for the zero-money shadow tracker. No network."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta
from io import StringIO
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

import paper_settlement as settle
import shadow_tracker as shadow
import spread_cost

EASTERN = ZoneInfo("America/New_York")
FIXTURE_EXCLUDE = "ZZZA,ZZZB"
BOOKS = [
    ROOT / "stocks" / "paper" / "ledger.json",
    ROOT / "stocks" / "day-trade" / "book.json",
    ROOT / "stocks" / "crypto.json",
    ROOT / "scripts" / "swing-params.json",
]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def session_days(count, end=date(2026, 12, 24)):
    days = []
    probe = end
    while len(days) < count:
        if settle.is_nyse_session(probe):
            days.append(probe)
        probe -= timedelta(days=1)
    days.reverse()
    return days


def series_for(days, close=10.0, volume=1_000_000):
    out = {}
    price = close
    for index, day in enumerate(days):
        high = price + 0.2
        low = price - 0.2
        out[day.isoformat()] = {
            "open": price,
            "high": high,
            "low": low,
            "close": price,
            "volume": volume,
        }
        price = price + (0.05 if index % 2 == 0 else -0.03)
    return out


def write_shadow(folder, rules):
    folder = Path(folder)
    (folder / "signals").mkdir(parents=True, exist_ok=True)
    (folder / "rules.json").write_text(
        json.dumps(
            {
                "kind": "shadow-tracker",
                "notTraded": True,
                "notTesterPass": True,
                "zeroMoney": True,
                "rules": rules,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    (folder / "trades.json").write_text(json.dumps(shadow.empty_trades(), indent=2) + "\n", encoding="utf-8")
    (folder / "summary.json").write_text("{}\n", encoding="utf-8")
    return folder


class ShadowTrackerTest(unittest.TestCase):
    def setUp(self):
        self._exclude = patch.dict(os.environ, {"SHADOW_EXCLUDE": FIXTURE_EXCLUDE}, clear=False)
        self._exclude.start()

    def tearDown(self):
        self._exclude.stop()

    def test_live_registry_is_empty_and_says_not_traded(self):
        rules = json.loads((ROOT / "stocks" / "paper" / "shadow" / "rules.json").read_text(encoding="utf-8"))
        self.assertEqual(rules.get("rules"), [])
        for key in ("notTraded", "notTesterPass", "zeroMoney", "informationalOnly"):
            self.assertTrue(rules.get(key), key)
        live_plugins = list((SCRIPTS / "shadow_rules").glob("*.py"))
        self.assertEqual([path.name for path in live_plugins], ["__init__.py"])
        fixture = ROOT / "tests" / "shadow" / "fixture_rule.py"
        self.assertTrue(fixture.is_file())
        self.assertNotIn("fixture_rule", json.dumps(rules))
        self.assertFalse((ROOT / "stocks" / "paper" / "shadow" / "exclude.json").exists())

    def test_exclude_list_comes_from_env_fixture_tickers(self):
        blocked = shadow.load_exclude()
        self.assertEqual(blocked, {"ZZZA", "ZZZB"})
        universe = shadow.load_universe(exclude=blocked)
        self.assertNotIn("ZZZA", universe)
        self.assertNotIn("ZZZB", universe)
        source = (SCRIPTS / "shadow_tracker.py").read_text(encoding="utf-8")
        self.assertIn("SHADOW_EXCLUDE", source)
        self.assertNotIn("exclude.json", source)

    def test_missing_or_empty_secret_fails_closed_and_does_not_print_value(self):
        days = session_days(30, end=date(2026, 12, 24))
        rule = {
            "id": "fixture_rule",
            "name": "Fixture",
            "source": {"id": "test"},
            "added": days[20].isoformat(),
            "hold_days": 1,
            "max_positions": 1,
        }
        for value in (None, "", "   ", ","):
            with tempfile.TemporaryDirectory() as tmp:
                folder = write_shadow(tmp, [rule])
                env = os.environ.copy()
                if value is None:
                    env.pop("SHADOW_EXCLUDE", None)
                else:
                    env["SHADOW_EXCLUDE"] = value
                buf = StringIO()
                with patch.dict(os.environ, env, clear=True), patch("sys.stdout", buf):
                    code = shadow.run(
                        now=datetime(2026, 12, 22, 17, 0, tzinfo=EASTERN),
                        fetch=lambda symbols, now: {"AAA": series_for(days)},
                        shadow_dir=folder,
                        plugin_dir=ROOT / "tests" / "shadow",
                    )
                self.assertEqual(code, 0)
                self.assertEqual(json.loads((folder / "trades.json").read_text(encoding="utf-8"))["closed"], [])
                self.assertEqual(json.loads((folder / "summary.json").read_text(encoding="utf-8")), {})
                logged = buf.getvalue()
                self.assertIn("Shadow exclusion list is not configured", logged)
                self.assertNotIn("ZZZA", logged)
                self.assertNotIn(FIXTURE_EXCLUDE, logged)

    def test_imports_frozen_cost_model(self):
        source = (SCRIPTS / "shadow_tracker.py").read_text(encoding="utf-8")
        self.assertIn("import spread_cost", source)
        self.assertNotIn("def cost_side", source)
        self.assertNotIn("def corwin_schultz_spread", source)
        self.assertIs(shadow.spread_cost.cost_side, spread_cost.cost_side)

    def test_empty_registry_writes_only_shadow_files(self):
        before = {str(path): sha(path) for path in BOOKS if path.is_file()}
        with tempfile.TemporaryDirectory() as tmp:
            folder = write_shadow(tmp, [])
            code = shadow.run(
                now=datetime(2026, 12, 24, 17, 0, tzinfo=EASTERN),
                fetch=lambda symbols, now: {},
                shadow_dir=folder,
            )
            self.assertEqual(code, 0)
            summary = json.loads((folder / "summary.json").read_text(encoding="utf-8"))
            self.assertTrue(summary["empty"])
            self.assertTrue(summary["zeroMoney"])
            self.assertTrue(summary["notTesterPass"])
        after = {str(path): sha(path) for path in BOOKS if path.is_file()}
        self.assertEqual(before, after)

    def test_fixture_rule_enters_and_exits_at_next_open(self):
        days = session_days(30, end=date(2026, 12, 24))
        bars = {"AAA": series_for(days), "ZZZA": series_for(days)}
        rule = {
            "id": "fixture_rule",
            "name": "Fixture",
            "source": {"id": "test", "date": "2026-12-01"},
            "added": days[20].isoformat(),
            "hold_days": 1,
            "max_positions": 1,
            "universe": {"min_price": 5, "min_adv": 5_000_000},
        }
        with tempfile.TemporaryDirectory() as tmp:
            folder = write_shadow(tmp, [rule])
            universe = Path(tmp) / "universe.json"
            universe.write_text(json.dumps({"symbols": ["AAA", "ZZZA"]}), encoding="utf-8")
            shadow.run(
                now=datetime(2026, 12, 22, 17, 0, tzinfo=EASTERN),
                fetch=lambda symbols, now: bars,
                shadow_dir=folder,
                plugin_dir=ROOT / "tests" / "shadow",
                universe_path=universe,
            )
            trades = json.loads((folder / "trades.json").read_text(encoding="utf-8"))
            self.assertTrue(trades["closed"], "fixture rule should close at least one next-open round trip")
            for row in trades["closed"]:
                self.assertEqual(row["symbol"], "AAA")
                self.assertIsNotNone(row.get("nets"))
                self.assertIn("net1x", row["nets"])
                self.assertIn("net15x", row["nets"])
                self.assertIn("net2x", row["nets"])
                self.assertEqual(row["entryPrice"], bars["AAA"][row["entryDate"]]["open"])
                self.assertEqual(row["exitPrice"], bars["AAA"][row["exitDate"]]["open"])
            summary = json.loads((folder / "summary.json").read_text(encoding="utf-8"))
            self.assertFalse(summary["notTraded"] is False)
            blob = json.dumps(summary) + json.dumps(trades)
            self.assertNotIn("ZZZA", blob)

    def test_missing_bars_hold_then_close_after_five_sessions(self):
        days = session_days(30, end=date(2026, 12, 24))
        full = series_for(days)
        rule = {
            "id": "fixture_rule",
            "name": "Fixture",
            "source": {"id": "test"},
            "added": days[20].isoformat(),
            "hold_days": 10,
            "max_positions": 1,
        }
        signal_day = days[20]
        entry_day = settle.next_nyse_session(signal_day)
        with tempfile.TemporaryDirectory() as tmp:
            folder = write_shadow(tmp, [rule])
            universe = Path(tmp) / "universe.json"
            universe.write_text(json.dumps({"symbols": ["AAA"]}), encoding="utf-8")
            shadow.run(
                now=datetime(entry_day.year, entry_day.month, entry_day.day, 17, 0, tzinfo=EASTERN),
                fetch=lambda symbols, now: {"AAA": full},
                shadow_dir=folder,
                plugin_dir=ROOT / "tests" / "shadow",
                universe_path=universe,
            )
            trades = json.loads((folder / "trades.json").read_text(encoding="utf-8"))
            self.assertEqual(len(trades["open"]), 1)
            cut = {key: value for key, value in full.items() if key <= entry_day.isoformat()}
            later = settle.next_nyse_session(entry_day)
            for _ in range(4):
                shadow.run(
                    now=datetime(later.year, later.month, later.day, 17, 0, tzinfo=EASTERN),
                    fetch=lambda symbols, now, series=cut: {"AAA": series},
                    shadow_dir=folder,
                    plugin_dir=ROOT / "tests" / "shadow",
                    universe_path=universe,
                )
                held = json.loads((folder / "trades.json").read_text(encoding="utf-8"))
                self.assertEqual(len(held["open"]), 1)
                self.assertEqual(held["closed"], [])
                later = settle.next_nyse_session(later)
            shadow.run(
                now=datetime(later.year, later.month, later.day, 17, 0, tzinfo=EASTERN),
                fetch=lambda symbols, now, series=cut: {"AAA": series},
                shadow_dir=folder,
                plugin_dir=ROOT / "tests" / "shadow",
                universe_path=universe,
            )
            done = json.loads((folder / "trades.json").read_text(encoding="utf-8"))
            self.assertEqual(done["open"], [])
            self.assertEqual(len(done["closed"]), 1)
            self.assertEqual(done["closed"][0]["reason"], "missing-bars")
            self.assertIn("2x-stress", done["closed"][0]["flag"])

    def test_hold_days_sixty_is_accepted(self):
        payload, rules = shadow.load_rules(ROOT / "stocks" / "paper" / "shadow" / "rules.json")
        self.assertEqual(rules, [])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "rules.json"
            path.write_text(
                json.dumps({"rules": [{"id": "long_hold", "hold_days": 60, "max_positions": 2}]}),
                encoding="utf-8",
            )
            _payload, loaded = shadow.load_rules(path)
            self.assertEqual(loaded[0]["hold_days"], 60)

    def test_does_not_copy_paper_settlement(self):
        source = (SCRIPTS / "shadow_tracker.py").read_text(encoding="utf-8")
        self.assertLess(len(source.splitlines()), 700)
        self.assertIn("import paper_settlement as settle", source)
        self.assertNotIn("def settle_book", source)
        self.assertNotIn("stocks/paper/ledger.json", source.replace("BOOK_PATHS", ""))

    def test_swing_and_aapl_replays_match_main(self):
        import subprocess

        def show(path):
            for ref in ("origin/main", "main"):
                result = subprocess.run(
                    ["git", "show", ref + ":" + path],
                    cwd=ROOT,
                    capture_output=True,
                )
                if result.returncode == 0:
                    return result.stdout
            fetched = subprocess.run(
                ["git", "fetch", "--no-tags", "origin", "main:refs/remotes/origin/main"],
                cwd=ROOT,
                capture_output=True,
            )
            if fetched.returncode == 0:
                result = subprocess.run(
                    ["git", "show", "origin/main:" + path],
                    cwd=ROOT,
                    capture_output=True,
                )
                if result.returncode == 0:
                    return result.stdout
            self.fail("could not read origin/main:" + path)

        self.assertEqual((SCRIPTS / "paper_settlement.py").read_bytes(), show("scripts/paper_settlement.py"))
        self.assertEqual((SCRIPTS / "replay-swing-scan.py").read_bytes(), show("scripts/replay-swing-scan.py"))
        self.assertEqual((SCRIPTS / "test_swing_replay.py").read_bytes(), show("scripts/test_swing_replay.py"))
        self.assertEqual((ROOT / "stocks" / "paper" / "ledger.json").read_bytes(), show("stocks/paper/ledger.json"))
        self.assertEqual((ROOT / "stocks" / "day-trade" / "book.json").read_bytes(), show("stocks/day-trade/book.json"))
        self.assertEqual((ROOT / "stocks" / "crypto.json").read_bytes(), show("stocks/crypto.json"))
        self.assertEqual((ROOT / "scripts" / "swing-params.json").read_bytes(), show("scripts/swing-params.json"))

        spec = importlib.util.spec_from_file_location("replay_main", SCRIPTS / "replay-swing-scan.py")
        replay = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(replay)
        row = {
            "symbol": "AAA",
            "above200": True,
            "sma200": 46.0,
            "sma50": 48.0,
            "sma200Rising": True,
            "vsSma200": 8.0,
            "drop21": -6.0,
            "avgDollarVolume": 25_000_000,
            "rewardRisk": 2.4,
            "swingBase": 48,
            "swingSignals": ["RSI turning up", "Lower BB bounce", "Volume reversal", "Uptrend pullback"],
            "flags": [],
            "shock": False,
            "planStyle": "limit",
            "price": 50.0,
            "entryHigh": 47.5,
            "entryLow": 46.8,
            "stop": 44.0,
        }
        replay.apply_gates(row)
        self.assertTrue(row["swingEligible"])

        from test_paper_settlement import cost_book, write_sp500_test_cache, complete_sp500_list, bar, at

        live = cost_book()
        live["workingOrders"][0]["symbol"] = "AAPL"
        live["workingOrders"][0]["name"] = "Apple"
        live["sp500Symbols"] = complete_sp500_list("AAPL")
        write_sp500_test_cache("AAPL")
        filled, _applied = settle.settle_book(
            live,
            {"AAPL": {"2026-12-14": bar(48.20, 49, 46.10, 47.55)}},
            at("2026-12-14T16:30:00-05:00"),
        )
        self.assertEqual(filled["openPositions"][0]["costPath"], "large-cap")
        self.assertEqual(settle.dumps(filled), settle.dumps(filled))

        with tempfile.TemporaryDirectory() as tmp:
            main_settle = Path(tmp) / "paper_settlement.py"
            main_settle.write_bytes(show("scripts/paper_settlement.py"))
            self.assertEqual(main_settle.read_bytes(), (SCRIPTS / "paper_settlement.py").read_bytes())

    def test_workflow_passes_shadow_exclude_only_to_shadow_step(self):
        workflow = (ROOT / ".github" / "workflows" / "paper-settlement.yml").read_text(encoding="utf-8")
        self.assertEqual(workflow.count("SHADOW_EXCLUDE: ${{ secrets.SHADOW_EXCLUDE }}"), 1)
        shadow_step = workflow.split("Update the shadow tracker", 1)[1].split("Commit shadow log", 1)[0]
        self.assertIn("SHADOW_EXCLUDE: ${{ secrets.SHADOW_EXCLUDE }}", shadow_step)
        settle_step = workflow.split("Settle the paper book", 1)[1].split("Write the daily paper scorecard", 1)[0]
        self.assertNotIn("SHADOW_EXCLUDE", settle_step)


class ShadowUiContractTest(unittest.TestCase):
    def test_stocks_page_labels_shadow_section(self):
        html = (ROOT / "stocks" / "index.html").read_text(encoding="utf-8")
        self.assertIn("Shadow tracking (not traded)", html)
        self.assertIn("near-miss ideas tracked with zero money, not Tester passes, informational only", html)
        js = (ROOT / "stocks" / "shadow.js").read_text(encoding="utf-8")
        self.assertNotIn("BLOCKED", js)
        self.assertNotIn("exclude.json", js)
        self.assertIn("paper/shadow/summary.json", js)


if __name__ == "__main__":
    unittest.main()
