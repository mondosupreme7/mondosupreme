#!/usr/bin/env python3
"""Quote-refresh regime and after-close due checks. No network."""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCREENER_PATH = ROOT / "scripts" / "update-oversold-stocks.py"
FLAGS_PATH = ROOT / "scripts" / "screener_run_flags.py"
WORKFLOW = ROOT / ".github" / "workflows" / "stock-screener.yml"


def load_screener():
    spec = importlib.util.spec_from_file_location("update_oversold_stocks", SCREENER_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_flags():
    spec = importlib.util.spec_from_file_location("screener_run_flags", FLAGS_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


screener = load_screener()
flags = load_flags()


def paths_under(text, heading):
    """Paths listed under one `on:` key such as `  push:`."""
    lines = text.splitlines()
    start = None
    for index, line in enumerate(lines):
        if line == heading:
            start = index + 1
            break
    if start is None:
        raise AssertionError(heading)
    found = []
    in_paths = False
    for line in lines[start:]:
        if line.startswith("  ") and not line.startswith("   "):
            break
        stripped = line.strip()
        if stripped == "paths:":
            in_paths = True
            continue
        if in_paths and stripped.startswith("- "):
            found.append(stripped[2:].strip().strip("'\""))
            continue
        if in_paths:
            break
    return found


def git_add_paths(text):
    found = []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("git add "):
            found.extend(stripped.split()[2:])
    return found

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


class FreshnessPublishTest(unittest.TestCase):
    def test_price_only_patch_fails_the_series_gate(self):
        import data_freshness

        row = {
            "symbol": "BANR",
            "price": 61.03,
            "barDate": "2026-12-18",
            "series": {"c": [66.27]},
        }
        with self.assertRaises(data_freshness.FreshnessError):
            data_freshness.gate_stock_rows([row], at("2026-12-18T21:10:00Z"))

    def test_empty_research_list_is_a_failure(self):
        import data_freshness

        with self.assertRaises(data_freshness.FreshnessError):
            data_freshness.gate_stock_rows([], at("2026-12-18T21:10:00Z"))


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
        scanned = {"scannedAt": "2026-12-04T22:37:00Z", "fetchedAt": "2026-12-04T22:37:00Z"}
        self.assertTrue(screener.scan_covers_session(scanned, screener.ny_session_date(late)))
        self.assertFalse(screener.after_close_due(at("2026-12-04T23:41:00Z"), scanned))
        self.assertFalse(screener.after_close_due(late, scanned))
        # A quote refresh stamp after the close is not a full scan.
        quote_after = {"fetchedAt": "2026-12-04T22:37:00Z"}
        self.assertFalse(screener.scan_covers_session(quote_after, screener.ny_session_date(late)))
        self.assertTrue(screener.after_close_due(late, quote_after))
        # The slot's own stamp is after midnight UTC and still Friday evening.
        own = {"scannedAt": "2026-12-05T01:43:00Z", "fetchedAt": "2026-12-05T01:43:00Z"}
        self.assertEqual(screener.ny_session_date(screener.fetched_moment(own)).isoformat(), "2026-12-04")
        self.assertFalse(screener.after_close_due(late, own))

    def test_missed_thursday_close_is_due_at_the_next_utc_day_slot(self):
        # 01:43 UTC Friday is Thursday 20:43 EST. A 15:56 ET quote stamp does not cover the close.
        moment = at("2026-12-04T01:43:00Z")
        self.assertEqual(screener.ny_session_date(moment).isoformat(), "2026-12-03")
        previous = stale_snapshot("2026-12-03T20:56:18Z")
        self.assertTrue(screener.after_close_due(moment, previous))
        self.assertFalse(screener.scan_covers_session({"fetchedAt": "not-a-stamp"}, screener.ny_session_date(moment)))
        self.assertTrue(screener.after_close_due(moment, {"fetchedAt": "not-a-stamp"}))
        self.assertTrue(screener.after_close_due(moment, {}))

    def test_early_start_waits_and_weekend_morning_catches_a_missed_friday(self):
        # 21:10 UTC is 16:10 EST, before the 16:15 mark. Thursday is already covered.
        early = at("2026-12-03T21:10:00Z")
        self.assertFalse(screener.after_close_due(early, {"scannedAt": "2026-12-02T22:00:00Z"}))
        # Saturday morning still scans Friday when Friday's close was missed.
        saturday = at("2026-12-05T15:00:00Z")
        self.assertEqual(screener.ny_session_date(saturday).isoformat(), "2026-12-05")
        self.assertTrue(screener.after_close_due(saturday, {"scannedAt": "2026-12-03T22:37:00Z"}))
        self.assertFalse(screener.after_close_due(saturday, {"scannedAt": "2026-12-04T22:37:00Z"}))
        # A delayed 01:43 UTC Friday slot that starts at 07:13 UTC is Friday 02:13 EST.
        delayed = at("2026-12-18T07:13:00Z")
        self.assertTrue(screener.after_close_due(delayed, {"scannedAt": "2026-12-11T05:56:41Z"}))

    def test_summer_late_slot_is_still_the_prior_session(self):
        # 01:43 UTC Saturday is Friday 21:43 EDT.
        moment = at("2026-07-11T01:43:00Z")
        self.assertEqual(screener.ny_session_date(moment).isoformat(), "2026-07-10")
        self.assertTrue(screener.after_close_due(moment, {"scannedAt": "2026-07-10T20:10:00Z"}))
        self.assertFalse(screener.after_close_due(moment, {"scannedAt": "2026-07-10T22:37:00Z"}))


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
        self.assertIn("github.event_name != 'pull_request'", text)
        self.assertIn("\n  workflow_dispatch:\n", text)
        self.assertIn("SCHEDULE: ${{ github.event.schedule }}", text)
        self.assertIn("python3 scripts/screener_run_flags.py", text)
        self.assertIn("STOCKS_FORCE: ${{ steps.flags.outputs.force }}", text)
        self.assertIn("STOCKS_AFTER_CLOSE: ${{ steps.flags.outputs.after_close }}", text)
        self.assertIn("STOCKS_REFRESH_UNIVERSE: ${{ steps.flags.outputs.refresh_universe }}", text)
        self.assertIn("STOCKS_UNIVERSE_ONLY: ${{ steps.flags.outputs.universe_only }}", text)
        self.assertNotIn("github.event_name == 'push') && '1'", text)
        code_paths = [
            "scripts/update-oversold-stocks.py",
            "scripts/test_oversold_refresh.py",
            "scripts/test_alpaca_prices.py",
            "scripts/alpaca_data.py",
            ".github/workflows/stock-screener.yml",
            "scripts/screener_run_flags.py",
        ]
        self.assertEqual(paths_under(text, "  pull_request:"), code_paths)
        self.assertEqual(paths_under(text, "  push:"), code_paths + ["stocks/.rerun/screener"])
        added = git_add_paths(text)
        self.assertEqual(
            added,
            [
                "home-summary.json",
                "stocks/oversold.json",
                "stocks/config-drift.json",
                "stocks/config-drift.md",
                "home-summary.json",
                "stocks/oversold.json",
                "stocks/picks-history.json",
                "scripts/universe.json",
                "stocks/config-drift.json",
                "stocks/config-drift.md",
                "paper-trading/logs",
            ],
        )
        self.assertIn("if: always()", text)
        self.assertIn("continue-on-error: true", text)
        self.assertIn("steps.fetch.outcome == 'failure'", text)
        self.assertTrue(set(added).isdisjoint(paths_under(text, "  push:")))
        self.assertNotIn(".rerun", SCREENER_PATH.read_text(encoding="utf-8"))
        # The screener does not deploy. Its App push starts pages.yml, which does.
        self.assertNotIn("actions/deploy-pages@", text)
        pages = (ROOT / ".github" / "workflows" / "pages.yml").read_text(encoding="utf-8")
        self.assertIn("actions/deploy-pages@", pages)
        readme = (ROOT / "stocks" / ".rerun" / "README.md").read_text(encoding="utf-8")
        self.assertIn("stocks/.rerun/screener", readme)
        self.assertIn("stocks/.rerun/day-trade", readme)
        self.assertIn("timestamp", readme)
        self.assertIn("one-line pull request", readme)
        marker = (ROOT / "stocks" / ".rerun" / "screener").read_text(encoding="utf-8")
        self.assertEqual(marker.strip(), "placeholder")
        self.assertTrue(marker.endswith("\n"))


class ScanFlagTest(unittest.TestCase):
    def test_weekday_schedule_is_the_close_scan(self):
        chosen = flags.flags("schedule", "30 20 * * 1-5", False)
        self.assertEqual(
            chosen,
            {"force": "0", "after_close": "1", "refresh_universe": "0", "universe_only": "0"},
        )

    def test_sunday_cron_refreshes_the_universe_only(self):
        self.assertEqual(flags.SUNDAY_CRON, "15 12 * * 0")
        chosen = flags.flags("schedule", "15 12 * * 0", False)
        self.assertEqual(
            chosen,
            {"force": "0", "after_close": "0", "refresh_universe": "1", "universe_only": "1"},
        )

    def test_dispatch_and_code_push_still_force(self):
        forced = {"force": "1", "after_close": "0", "refresh_universe": "1", "universe_only": "0"}
        self.assertEqual(flags.flags("workflow_dispatch", "", False), forced)
        self.assertEqual(flags.flags("push", "", False), forced)

    def test_marker_push_matches_the_weekday_close_scan(self):
        weekday = flags.flags("schedule", "41 23 * * 1-5", False)
        self.assertEqual(flags.flags("push", "", True), weekday)
        payload = {
            "commits": [
                {
                    "added": ["scripts/screener_run_flags.py"],
                    "modified": ["stocks/.rerun/screener", ".github/workflows/stock-screener.yml"],
                    "removed": [],
                }
            ],
            "head_commit": {"added": [], "modified": ["stocks/.rerun/screener"], "removed": []},
        }
        self.assertTrue(flags.marker_touched(payload))
        self.assertFalse(flags.marker_touched({"commits": [{"modified": ["scripts/update-oversold-stocks.py"]}]}))
        self.assertTrue(flags.marker_touched({"head_commit": {"added": ["stocks/.rerun/screener"]}}))

    def test_cli_writes_schedule_flags_without_reading_a_push_payload(self):
        env = os.environ.copy()
        env["EVENT_NAME"] = "schedule"
        env["SCHEDULE"] = "30 21 * * 1-5"
        env["EVENT_PATH"] = "/tmp/screener-event-does-not-exist.json"
        env.pop("GITHUB_OUTPUT", None)
        result = subprocess.run(
            [sys.executable, str(FLAGS_PATH)],
            check=True,
            capture_output=True,
            text=True,
            env=env,
        )
        self.assertEqual(
            result.stdout,
            "force=0\nafter_close=1\nrefresh_universe=0\nuniverse_only=0\n",
        )

    def test_cli_writes_marker_push_flags_to_github_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            event_path = Path(tmp) / "event.json"
            event_path.write_text(
                json.dumps({"commits": [{"added": [], "modified": ["stocks/.rerun/screener"], "removed": []}]}),
                encoding="utf-8",
            )
            output_path = Path(tmp) / "output.txt"
            env = os.environ.copy()
            env["EVENT_NAME"] = "push"
            env["SCHEDULE"] = ""
            env["EVENT_PATH"] = str(event_path)
            env["GITHUB_OUTPUT"] = str(output_path)
            result = subprocess.run(
                [sys.executable, str(FLAGS_PATH)],
                check=True,
                capture_output=True,
                text=True,
                env=env,
            )
            expected = "force=0\nafter_close=1\nrefresh_universe=0\nuniverse_only=0\n"
            self.assertEqual(result.stdout, expected)
            self.assertEqual(output_path.read_text(encoding="utf-8"), expected)


def ohlc_bars(count, start=40.0, step=0.25):
    rows = []
    for index in range(count):
        close = start + index * step
        rows.append({
            "time": 1_700_000_000 + index * 86400,
            "open": close,
            "high": close + 1.0,
            "low": close - 1.0,
            "close": close,
            "volume": 1_500_000,
        })
    return rows


class Sma200HistoryTest(unittest.TestCase):
    def test_two_hundred_bars_match_a_manual_mean(self):
        bars = ohlc_bars(220)
        row = screener.analyze("LONG", bars, "Long Co", "NMS")
        closes = [bar["close"] for bar in bars]
        manual = sum(closes[-200:]) / 200
        self.assertEqual(row["sma200"], round(manual, 2))
        self.assertIsNotNone(row["vsSma200"])
        self.assertEqual(row["vsSma200"], round((closes[-1] / manual - 1.0) * 100, 2))
        self.assertIs(row["sma200Rising"], True)
        self.assertEqual(row["above200"], closes[-1] > manual)
        screener.build_copy(row, {})
        cited = format(abs(row["vsSma200"]), ".1f") + "% " + (
            "under" if row["vsSma200"] < 0 else "above"
        ) + " the 200-day average"
        self.assertIn(cited, row["why"])
        self.assertIn("the 200-day average", row["why"])

    def test_short_history_omits_the_200_day_phrase(self):
        bars = ohlc_bars(199)
        row = screener.analyze("SHORT", bars, "Short Co", "NMS")
        self.assertIsNone(row["sma200"])
        self.assertIsNone(row["vsSma200"])
        self.assertIsNone(row["sma200Rising"])
        self.assertFalse(row["above200"])
        screener.build_copy(row, {})
        self.assertNotIn("200-day average", row["why"])
        self.assertNotIn("Below the 200-day", row["flags"])
        self.assertNotIn("200-day", row["chips"]["setup"])
        self.assertNotIn("Below the 200-day", row["why"])

    def test_median_dollar_volume_is_recorded_beside_the_mean(self):
        bars = ohlc_bars(220)
        row = screener.analyze("LONG", bars, "Long Co", "NMS")
        self.assertIn("avgDollarVolume", row)
        self.assertIn("medianDollarVolume20", row)
        window = bars[-20:]
        dollars = sorted(bar["close"] * bar["volume"] for bar in window)
        expected = (dollars[9] + dollars[10]) / 2.0
        self.assertEqual(row["medianDollarVolume20"], round(expected))
        # The swing liquidity gate still reads the existing mean field.
        self.assertGreater(row["avgDollarVolume"], 0)

    def test_why_200_day_percent_equals_vs_sma200(self):
        bars = ohlc_bars(220, start=80.0, step=-0.15)
        row = screener.analyze("DOWN", bars, "Down Co", "NMS")
        screener.build_copy(row, {})
        self.assertIsNotNone(row["vsSma200"])
        cited = format(abs(row["vsSma200"]), ".1f") + "% " + (
            "under" if row["vsSma200"] < 0 else "above"
        ) + " the 200-day average"
        self.assertIn(cited, row["why"])
        self.assertNotEqual(
            format(abs(row["vsSma50"]), ".1f"),
            format(abs(row["vsSma200"]), ".1f"),
        )

    def test_quote_refresh_keeps_sma200_when_the_window_is_short(self):
        published = screener.analyze("KEEP", ohlc_bars(220), "Keep Co", "NMS")
        screener.build_copy(published, {})
        kept = published["sma200"]
        short = ohlc_bars(126)
        fresh = screener.analyze("KEEP", short, "Keep Co", "NMS")
        self.assertIsNone(fresh["sma200"])
        screener.apply_quote_fields(published, fresh, short)
        self.assertEqual(published["sma200"], kept)
        self.assertIsNotNone(published["vsSma200"])
        self.assertEqual(screener.QUOTE_SPAN, "2y")
        self.assertGreaterEqual(screener.SMA200_BARS, 200)
        self.assertGreaterEqual(screener.SMA200_RISING_BARS, 219)

    def test_refresh_copy_omits_200_day_when_vs_sma200_is_null(self):
        row = screener.analyze("SHORT", ohlc_bars(80), "Short Co", "NMS")
        row["why"] = (
            "Short Co (SHORT) is on the oversold research list. "
            "Price is 4.0% under the 50-day average and 4.0% under the 200-day average. "
            "Caution: Below the 200-day."
        )
        row["flags"] = ["Below the 200-day"]
        row["chips"] = {"setup": "RSI 30.0 · below 200-day", "risk": "Below the 200-day"}
        screener.refresh_trend_copy(row)
        self.assertIsNone(row["vsSma200"])
        self.assertNotIn("200-day average", row["why"])
        self.assertNotIn("Below the 200-day", row["flags"])
        self.assertNotIn("200-day", row["chips"]["setup"])
        self.assertNotIn("Below the 200-day", row["chips"].get("risk") or "")


def knife_refresh_row(risk):
    """A shocked row whose published risk chip can already be bloated."""
    return {
        "shock": True,
        "vsSma200": -20.0,
        "above200": False,
        "sma50": 10.0,
        "sma200": 12.0,
        "price": 8.0,
        "flags": ["Falling knife", "Below the 200-day"],
        "chips": {
            "setup": "RSI 25.0 · not turned up · below 200-day",
            "risk": risk,
        },
        "why": "Price is 20.0% under the 200-day average. Caution: Falling knife; Below the 200-day.",
    }


class RiskChipRefreshTest(unittest.TestCase):
    def test_refresh_copy_keeps_one_copy_of_a_repeated_risk_flag(self):
        row = knife_refresh_row(
            "Falling knife · Falling knife · Falling knife · Below the 200-day"
        )
        screener.refresh_trend_copy(row)
        risk = row["chips"]["risk"]
        bits = [bit.strip() for bit in risk.split(" · ") if bit.strip()]
        self.assertEqual(bits.count("Falling knife"), 1)
        self.assertEqual(bits, ["Falling knife", "Below the 200-day"])
        self.assertEqual(risk, "Falling knife · Below the 200-day")

    def test_refresh_copy_risk_chip_is_unchanged_on_a_second_pass(self):
        row = knife_refresh_row("Falling knife · Below the 200-day")
        screener.refresh_trend_copy(row)
        first = row["chips"]["risk"]
        screener.refresh_trend_copy(row)
        self.assertEqual(row["chips"]["risk"], first)
        self.assertEqual(first, "Falling knife · Below the 200-day")
        bloated = knife_refresh_row(
            " · ".join(["Falling knife"] * 14 + ["Below the 200-day"])
        )
        screener.refresh_trend_copy(bloated)
        cleaned = bloated["chips"]["risk"]
        screener.refresh_trend_copy(bloated)
        self.assertEqual(bloated["chips"]["risk"], cleaned)
        self.assertEqual(cleaned, "Falling knife · Below the 200-day")


if __name__ == "__main__":
    unittest.main()
