#!/usr/bin/env python3
"""Quote-refresh regime and after-close due checks. No network."""

from __future__ import annotations

import importlib.util
import unittest
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCREENER_PATH = ROOT / "scripts" / "update-oversold-stocks.py"
WORKFLOW = ROOT / ".github" / "workflows" / "stock-screener.yml"


def load_screener():
    spec = importlib.util.spec_from_file_location("update_oversold_stocks", SCREENER_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


screener = load_screener()

STALE_MARKET = {"symbol": "SPY", "price": 728.32, "vsSma50": -3.81, "vsSma200": -0.68}
STALE_REGIME = {
    "symbol": "SPY",
    "vsSma200": -0.68,
    "newEntriesBlocked": True,
    "note": "No new trades: SPY is 0.7% under its 200-day.",
}


def at(stamp):
    return datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def bars_ending(base, last, count=200):
    rows = [{"close": base} for _ in range(count - 1)]
    rows.append({"close": last})
    return rows


def stale_snapshot(fetched_at):
    return {
        "fetchedAt": fetched_at,
        "market": dict(STALE_MARKET),
        "regime": dict(STALE_REGIME),
    }


class RegimeRefreshTest(unittest.TestCase):
    def test_quote_refresh_recomputes_regime_from_fresh_bars(self):
        previous = stale_snapshot("2026-12-03T20:56:18Z")
        bars = bars_ending(734.43, 739.18)
        market, regime = screener.quote_snapshot_context(previous, bars)
        sma200 = (734.43 * 199 + 739.18) / 200
        sma50 = (734.43 * 49 + 739.18) / 50
        self.assertEqual(market["symbol"], "SPY")
        self.assertEqual(market["price"], 739.18)
        self.assertEqual(market["vsSma50"], round((739.18 / sma50 - 1.0) * 100, 2))
        self.assertEqual(market["vsSma200"], round((739.18 / sma200 - 1.0) * 100, 2))
        self.assertGreater(market["vsSma50"], 0)
        self.assertGreater(market["vsSma200"], 0)
        self.assertNotEqual(market["price"], previous["market"]["price"])
        self.assertNotEqual(market["vsSma50"], previous["market"]["vsSma50"])
        self.assertNotEqual(market["vsSma200"], previous["market"]["vsSma200"])
        self.assertEqual(regime, screener.regime_block(market))
        self.assertEqual(regime["vsSma200"], market["vsSma200"])
        self.assertFalse(regime["newEntriesBlocked"])
        self.assertEqual(regime["note"], screener.regime_note(market["vsSma200"]))
        self.assertIn("above its 200-day", regime["note"])
        self.assertNotEqual(regime, previous["regime"])
        self.assertTrue(screener.regime_block(previous["market"])["newEntriesBlocked"])

    def test_fresh_bars_under_the_average_still_block_entries(self):
        previous = stale_snapshot("2026-12-03T20:56:18Z")
        market, regime = screener.quote_snapshot_context(previous, bars_ending(734.43, 700.0))
        self.assertLess(market["price"], 734.43)
        self.assertLess(market["vsSma200"], 0)
        self.assertTrue(regime["newEntriesBlocked"])
        self.assertEqual(regime["newEntriesBlocked"], market["vsSma200"] < 0)
        self.assertTrue(regime["note"].startswith("No new trades: SPY is "))
        self.assertEqual(regime, screener.regime_block(market))

    def test_short_history_keeps_the_previous_block(self):
        previous = stale_snapshot("2026-12-03T20:56:18Z")
        market, regime = screener.quote_snapshot_context(previous, bars_ending(734.43, 739.18, count=199))
        self.assertEqual(market, STALE_MARKET)
        self.assertEqual(regime, STALE_REGIME)
        self.assertEqual(screener.quote_market(previous, []), STALE_MARKET)


class AfterCloseDueTest(unittest.TestCase):
    def test_late_utc_slot_scans_once_for_the_prior_new_york_session(self):
        # 01:43 UTC Saturday is Friday 20:43 EST, still Friday's session.
        late = at("2026-12-05T01:43:00Z")
        self.assertEqual(screener.ny_session_date(late).isoformat(), "2026-12-04")
        quote = stale_snapshot("2026-12-04T20:56:18Z")
        self.assertIs(screener.covers_session_close(quote, screener.ny_session_date(late)), False)
        self.assertTrue(screener.after_close_due(late, quote))
        scanned = {"fetchedAt": "2026-12-04T22:37:00Z"}
        self.assertIs(screener.covers_session_close(scanned, screener.ny_session_date(late)), True)
        self.assertFalse(screener.after_close_due(at("2026-12-04T23:41:00Z"), scanned))
        self.assertFalse(screener.after_close_due(late, scanned))
        # The slot's own stamp is after midnight UTC and still Friday evening.
        own = {"fetchedAt": "2026-12-05T01:43:00Z"}
        self.assertEqual(screener.ny_session_date(screener.fetched_moment(own)).isoformat(), "2026-12-04")
        self.assertFalse(screener.after_close_due(late, own))

    def test_missed_thursday_close_is_due_at_the_next_utc_day_slot(self):
        # 01:43 UTC Friday is Thursday 20:43 EST. A 15:56 ET quote stamp does not cover the close.
        moment = at("2026-12-04T01:43:00Z")
        self.assertEqual(screener.ny_session_date(moment).isoformat(), "2026-12-03")
        previous = stale_snapshot("2026-12-03T20:56:18Z")
        self.assertTrue(screener.after_close_due(moment, previous))
        self.assertIsNone(screener.covers_session_close({"fetchedAt": "not-a-stamp"}, screener.ny_session_date(moment)))
        self.assertTrue(screener.after_close_due(moment, {"fetchedAt": "not-a-stamp"}))
        self.assertTrue(screener.after_close_due(moment, {}))

    def test_early_start_and_weekend_morning_are_not_due(self):
        # 21:10 UTC is 16:10 EST, before the 16:15 mark.
        early = at("2026-12-03T21:10:00Z")
        self.assertFalse(screener.after_close_due(early, {"fetchedAt": "2026-11-27T22:00:00Z"}))
        # Saturday afternoon UTC is Saturday morning in New York.
        saturday = at("2026-12-05T15:00:00Z")
        self.assertEqual(screener.ny_session_date(saturday).isoformat(), "2026-12-05")
        self.assertFalse(screener.after_close_due(saturday, {"fetchedAt": "2026-12-04T22:37:00Z"}))

    def test_summer_late_slot_is_still_the_prior_session(self):
        # 01:43 UTC Saturday is Friday 21:43 EDT.
        moment = at("2026-07-11T01:43:00Z")
        self.assertEqual(screener.ny_session_date(moment).isoformat(), "2026-07-10")
        self.assertTrue(screener.after_close_due(moment, {"fetchedAt": "2026-07-10T20:10:00Z"}))
        self.assertFalse(screener.after_close_due(moment, {"fetchedAt": "2026-07-10T22:37:00Z"}))


class WorkflowScheduleTest(unittest.TestCase):
    def test_fallback_crons_are_off_quarter_and_the_late_slot_is_tue_sat(self):
        text = WORKFLOW.read_text(encoding="utf-8")
        crons = [line.strip() for line in text.splitlines() if "cron:" in line]
        self.assertEqual(
            crons,
            [
                "- cron: '30 20 * * 1-5'",
                "- cron: '30 21 * * 1-5'",
                "- cron: '37 22 * * 1-5'",
                "- cron: '41 23 * * 1-5'",
                "- cron: '43 1 * * 2-6'",
                "- cron: '15 12 * * 0'",
            ],
        )
        self.assertNotIn("- cron: '43 1 * * 1-5'", text)
        self.assertIn("github.event.schedule != '15 12 * * 0'", text)
        self.assertIn("github.event_name != 'pull_request'", text)


if __name__ == "__main__":
    unittest.main()
