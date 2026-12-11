#!/usr/bin/env python3
"""Fixture tests for the swing scan replay. No network."""

from __future__ import annotations

import importlib.util
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
EASTERN = ZoneInfo("America/New_York")


def load_replay():
    spec = importlib.util.spec_from_file_location("replay_swing_scan", ROOT / "scripts" / "replay-swing-scan.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


replay = load_replay()
scan = replay.scan


def stamp(day, close=50.0):
    moment = datetime(day.year, day.month, day.day, 16, 0, tzinfo=EASTERN)
    return {
        "time": int(moment.timestamp()),
        "open": close,
        "high": close + 0.4,
        "low": close - 0.4,
        "close": close,
        "volume": 1_000_000,
    }


def clear_row():
    return {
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


class ReplayTests(unittest.TestCase):
    def test_replay_calls_the_live_gate_functions(self):
        self.assertIs(replay.scan.finalize_swing, scan.finalize_swing)
        self.assertIs(replay.scan.regime_block, scan.regime_block)
        self.assertIs(replay.scan.official_picks, scan.official_picks)
        self.assertIs(replay.scan.evaluate_picks, scan.evaluate_picks)
        row = clear_row()
        replay.apply_gates(row)
        self.assertTrue(row["swingEligible"])
        self.assertEqual(replay.funnel([row])["swingEligible"], 1)
        self.assertEqual(replay.funnel([row])["rewardRisk"], 1)
        weak = clear_row()
        weak["rewardRisk"] = 1.5
        replay.apply_gates(weak)
        self.assertFalse(weak["swingEligible"])
        self.assertEqual(replay.funnel([weak])["swingEligible"], 0)
        earnings = clear_row()
        replay.apply_gates(earnings, soon="2026-11-12")
        self.assertIn(scan.earnings_flag_label(), earnings["flags"])
        self.assertFalse(earnings["swingEligible"])
        bull = {"symbol": "SPY", "vsSma200": 3.0, "vsSma50": 1.0}
        bear = {"symbol": "SPY", "vsSma200": -0.4, "vsSma50": -1.0}
        self.assertEqual(scan.official_picks([row], bear), [])
        self.assertTrue(scan.regime_block(bear)["newEntriesBlocked"])
        self.assertEqual(len(scan.official_picks([row, dict(row, symbol="BBB")], bull)), 1)

    def test_slice_hides_later_bars_and_earnings_stay_inside_the_live_window(self):
        start = datetime(2026, 10, 1, 16, 0, tzinfo=EASTERN)
        bars = []
        for index in range(40):
            px = 20 + index * 0.1
            moment = start + timedelta(days=index)
            bars.append({
                "time": int(moment.timestamp()),
                "open": px,
                "high": px + 0.2,
                "low": px - 0.2,
                "close": px,
                "volume": 2_000_000,
            })
        day = datetime.fromtimestamp(bars[-1]["time"], EASTERN).date()
        future = dict(bars[-1])
        future["time"] = int((start + timedelta(days=80)).timestamp())
        future["open"] = 900
        future["high"] = 1000
        future["low"] = 900
        future["close"] = 999
        sliced = replay.bars_on_or_before(bars + [future], day)
        self.assertEqual(len(sliced), 40)
        row = scan.analyze("AAA", sliced, "AAA", "NYSE")
        self.assertNotEqual(row["price"], 999)
        self.assertAlmostEqual(row["price"], round(bars[-1]["close"], 2), places=2)
        self.assertEqual(replay.earnings_soon(day, ["2026-12-30"]), None)
        soon = replay.earnings_soon(day, [(day + timedelta(days=3)).isoformat(), "2026-01-01"])
        self.assertEqual(soon, (day + timedelta(days=3)).isoformat())
        self.assertIsNone(replay.earnings_soon(day, [(day - timedelta(days=1)).isoformat()]))

    def test_forward_simulation_uses_the_live_fill_and_a_closed_regime_logs_the_day(self):
        picked = datetime(2026, 11, 10, 16, 0, tzinfo=EASTERN).date()
        fill_day = datetime(2026, 11, 11, 16, 0, tzinfo=EASTERN)
        exit_day = datetime(2026, 11, 12, 16, 0, tzinfo=EASTERN)
        bars = [
            stamp(picked, 50),
            {
                "time": int(fill_day.timestamp()),
                "open": 48.0,
                "high": 49.0,
                "low": 46.1,
                "close": 47.5,
                "volume": 1_000_000,
            },
            {
                "time": int(exit_day.timestamp()),
                "open": 47.5,
                "high": 56.2,
                "low": 47.0,
                "close": 55.9,
                "volume": 1_000_000,
            },
        ]
        pick = {
            "symbol": "AAA",
            "status": "open",
            "pickedOn": "2026-11-10",
            "priceAtPick": 50.0,
            "entryLow": 46.09,
            "entryHigh": 46.65,
            "entryStyle": "limit",
            "stop": 42.75,
            "target": 55.81,
        }
        sim = replay.simulate_picks([pick], {"AAA": bars})
        self.assertEqual(sim["filled"], 1)
        self.assertEqual(len(sim["trades"]), 1)
        self.assertGreater(sim["trades"][0]["r"], 0)
        self.assertEqual(sim["trades"][0]["outcome"], "target hit")
        spy = []
        cursor = datetime(2025, 1, 2, 16, 0, tzinfo=EASTERN)
        for _ in range(230):
            spy.append(stamp(cursor.date(), 100))
            cursor += timedelta(days=1)
        spy[-1] = stamp(datetime(2026, 11, 10, 16, 0, tzinfo=EASTERN).date(), 80)
        # The last spy bar has to share the session date the replay asks for.
        session = datetime.fromtimestamp(spy[-1]["time"], EASTERN).date()
        report = replay.replay_sessions([session], {"AAA": bars}, {}, {}, spy)
        self.assertIn(session.isoformat(), report["regimeClosedDays"])
        self.assertEqual(report["perSession"][0]["official"], 0)
        self.assertEqual(report["promotion"]["promoted"], [])
        self.assertIn("not a performance claim", report["disclaimer"].lower())

    def test_trade_r_is_net_of_per_side_costs(self):
        """Worked example. Fill 46.65, stop 42.75, target hit at 55.81 (+19.64%).
        Gross R = 2.3492 (returnPct is rounded to 19.64, so the exit prints 55.8103).
        Net at 0.05% per side: entry 46.6733, exit 55.7821, risk 3.9233,
        R = (55.7821 - 46.6733) / 3.9233 = 2.322."""
        pick = {"status": "closed", "fillPrice": 46.65, "stop": 42.75, "returnPct": 19.64, "outcome": "target hit"}
        self.assertAlmostEqual(replay._trade_r(pick, 0.0), 2.3492, places=3)
        self.assertAlmostEqual(replay._trade_r(pick, 0.0005), 2.3222, places=3)
        self.assertAlmostEqual(replay.COST_PER_SIDE, 0.0005)
        loss = dict(pick, returnPct=-8.37, outcome="stop")
        self.assertLess(replay._trade_r(loss, 0.0005), replay._trade_r(loss, 0.0))

    def test_simulated_trades_carry_net_and_gross_r(self):
        picked = datetime(2026, 11, 10, 16, 0, tzinfo=EASTERN).date()
        fill_day = datetime(2026, 11, 11, 16, 0, tzinfo=EASTERN)
        exit_day = datetime(2026, 11, 12, 16, 0, tzinfo=EASTERN)
        bars = [stamp(picked, 50),
                {"time": int(fill_day.timestamp()), "open": 48.0, "high": 49.0, "low": 46.1, "close": 47.5, "volume": 1_000_000},
                {"time": int(exit_day.timestamp()), "open": 47.5, "high": 56.2, "low": 47.0, "close": 55.9, "volume": 1_000_000}]
        pick = {"symbol": "AAA", "status": "open", "pickedOn": "2026-11-10", "priceAtPick": 50.0, "entryLow": 46.09,
                "entryHigh": 46.65, "entryStyle": "limit", "stop": 42.75, "target": 55.81}
        sim = replay.simulate_picks([pick], {"AAA": bars})
        trade = sim["trades"][0]
        self.assertLess(trade["r"], trade["rGross"])
        gross_only = replay.simulate_picks([pick], {"AAA": bars}, cost=0.0)["trades"][0]
        self.assertEqual(gross_only["r"], trade["rGross"])

    def test_earnings_calendar_keeps_symbols_and_drops_removed_names(self):
        def fake(day):
            if day.isoformat() == "2026-11-13":
                return ["AAA", "RCL", "brk.b"]
            return []
        got = replay.fetch_earnings_calendar(datetime(2026, 11, 12).date(), datetime(2026, 11, 13).date(), fetch=fake)
        self.assertEqual(got["AAA"], ["2026-11-13"])
        self.assertNotIn("RCL", got)
        self.assertIn("BRK-B", got)
        self.assertIn(scan.NASDAQ_EARNINGS.split("?")[0], "https://api.nasdaq.com/api/calendar/earnings")

    def test_replay_is_not_scheduled(self):
        for path in (ROOT / ".github" / "workflows").glob("*.yml"):
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("replay-swing-scan.py", text, path.name)


if __name__ == "__main__":
    unittest.main()
