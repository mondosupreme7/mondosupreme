"""Synthetic bars for the paper day-trade shadow grader. No network."""

import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, time as dtime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import grade_day_trades as g  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DAY = "2026-12-10"


def bar(hm, o, h, l, c):
    hour, minute = hm.split(":")
    return dict(
        dt=datetime(2026, 12, 10, int(hour), int(minute), tzinfo=g.ET),
        o=float(o), h=float(h), l=float(l), c=float(c), v=1000.0,
    )


def short_cand(**overrides):
    cand = {
        "ticker": "TEST",
        "side": "short",
        "setup": "synthetic short",
        "pick": True,
        "trigger": {"condition": "break_below", "price": 100.0},
        "stop": 101.0,
        "target": 98.0,
        "window": {"start": "09:30", "end": "15:55"},
    }
    cand.update(overrides)
    return cand


class GradeMath(unittest.TestCase):
    def test_short_trigger_then_target(self):
        bars = [
            bar("09:30", 100.5, 101.0, 100.2, 100.4),
            bar("09:31", 100.2, 100.3, 99.8, 99.9),
            bar("09:32", 99.5, 99.7, 99.2, 99.4),
            bar("09:33", 98.4, 98.6, 97.9, 98.1),
        ]
        res = g.grade_fixed(short_cand(), bars, DAY)
        self.assertTrue(res["triggered"])
        self.assertEqual(res["status"], "target")
        self.assertEqual(res["trigger_time"], "09:31")
        self.assertEqual(res["minutes_to_trigger"], 1)
        self.assertEqual(res["entry"], 100.0)
        self.assertEqual(res["stop"], 101.0)
        self.assertEqual(res["exit"], 98.0)
        self.assertEqual(res["exit_time"], "09:33")
        # Gross R = (entry - exit) / (stop - entry) for a short. Net uses the engine fill.
        self.assertEqual(res["r"], 2.0)
        self.assertEqual(res["mfe_r"], 2.1)
        self.assertEqual(res["mae_r"], 0.3)
        self.assertEqual(res["r_net"], g.engine_net_r("short", 100.0, 101.0, 98.0, "target"))
        self.assertEqual(res["r_net"], 1.86)
        self.assertNotIn("raw", res)

    def test_stop_first_when_stop_and_target_share_a_bar(self):
        bars = [
            bar("09:31", 100.1, 100.2, 99.9, 100.0),
            # Low trades through the target and high trades through the stop.
            bar("09:32", 99.0, 101.4, 97.5, 100.5),
        ]
        res = g.grade_fixed(short_cand(), bars, DAY)
        self.assertEqual(res["status"], "stop")
        self.assertEqual(res["entry"], 100.0)
        self.assertEqual(res["exit"], 101.0)
        self.assertEqual(res["exit_time"], "09:32")
        self.assertEqual(res["r"], -1.0)
        # Favorable excursion on the stop bar is not credited.
        self.assertEqual(res["mfe_r"], 0.1)
        self.assertEqual(res["mae_r"], 1.4)
        self.assertEqual(res["r_net"], g.engine_net_r("short", 100.0, 101.0, 101.0, "stop"))
        self.assertEqual(res["r_net"], -1.05)

    def test_time_exit_uses_the_window_open_and_not_that_bar(self):
        bars = [
            bar("09:31", 100.2, 100.4, 99.7, 99.9),
            bar("10:15", 99.0, 99.5, 98.5, 99.2),
            bar("15:55", 98.0, 98.2, 97.5, 97.8),
        ]
        cand = short_cand(stop=102.0, target=90.0)
        res = g.grade_fixed(cand, bars, DAY)
        self.assertEqual(res["status"], "time_exit")
        self.assertEqual(res["entry"], 100.0)
        self.assertEqual(res["exit"], 98.0)
        self.assertEqual(res["exit_time"], "15:55")
        # risk = 102 - 100. The 15:55 bar is the exit and is not in MFE/MAE.
        self.assertEqual(res["r"], 1.0)
        self.assertEqual(res["mfe_r"], 0.75)
        self.assertEqual(res["mae_r"], 0.2)
        self.assertEqual(res["r_net"], g.engine_net_r("short", 100.0, 102.0, 98.0, "time_exit"))
        self.assertEqual(res["r_net"], 0.93)

    def test_not_triggered(self):
        bars = [
            bar("09:30", 101.0, 101.4, 100.6, 101.2),
            bar("09:45", 101.2, 101.8, 100.4, 101.5),
            bar("15:00", 100.8, 101.0, 100.2, 100.4),
        ]
        res = g.grade_fixed(short_cand(), bars, DAY)
        self.assertFalse(res["triggered"])
        self.assertEqual(res["status"], "not_triggered")
        self.assertIsNone(res["entry"])
        self.assertIsNone(res["r"])
        self.assertIsNone(res["r_net"])
        self.assertIsNone(res["mfe_r"])
        self.assertIsNone(res["mae_r"])
        self.assertIsNone(res["trigger_time"])

    def test_managed_breakeven_is_the_headline_and_raw_keeps_the_stop(self):
        bars = [
            bar("09:31", 100.1, 100.2, 99.9, 100.0),
            bar("09:32", 99.4, 99.5, 98.8, 99.2),
            bar("09:50", 99.8, 101.2, 99.7, 100.5),
        ]
        cand = short_cand(breakeven_at_r=1.0, target=90.0)
        res = g.grade_fixed(cand, bars, DAY)
        self.assertEqual(res["status"], "breakeven")
        self.assertEqual(res["exit"], 100.0)
        self.assertEqual(res["r"], 0.0)
        self.assertEqual(res["raw"]["status"], "stop")
        self.assertEqual(res["raw"]["exit"], 101.0)
        self.assertEqual(res["raw"]["r"], -1.0)
        self.assertEqual(res["r_net"], g.engine_net_r("short", 100.0, 101.0, 100.0, "breakeven"))
        self.assertEqual(res["raw"]["r_net"], g.engine_net_r("short", 100.0, 101.0, 101.0, "stop"))

    def test_engine_net_matches_the_hand_stops(self):
        # SAIL, NAVN, and ADBE were full stops. The hand scores are the engine's 2-decimal R.
        self.assertEqual(g.engine_net_r("short", 24.265, 24.41, 24.41, "stop"), -1.08)
        self.assertEqual(g.engine_net_r("short", 33.88, 34.13, 34.13, "stop"), -1.06)
        self.assertEqual(g.engine_net_r("short", 201.775, 202.73, 202.73, "stop"), -1.10)
        self.assertEqual(g.engine_net_r("short", 22.495, 22.68, 22.68, "stop"), -1.06)

    def test_r_of_signs_the_side_and_slippage(self):
        self.assertEqual(g.r_of(100, 98, 1, "short"), 2.0)
        self.assertEqual(g.r_of(100, 101, 1, "short"), -1.0)
        self.assertEqual(g.r_of(100, 102, 1, "long"), 2.0)
        self.assertEqual(g.r_of(100, 99, 1, "long"), -1.0)
        self.assertAlmostEqual(g.SLIP, 0.0005)
        short_net = g.r_of(50, 49, 0.5, "short", g.SLIP)
        entry, exit_px, risk = 50.0, 49.0, 0.5
        manual = ((entry * (1 - g.SLIP)) - (exit_px * (1 + g.SLIP))) / risk
        self.assertAlmostEqual(short_net, manual)

    def test_walk_exit_mfe_mae_are_price_distances(self):
        bars = [
            bar("09:31", 100.0, 100.4, 99.5, 99.8),
            bar("09:32", 99.8, 100.2, 99.0, 99.4),
        ]
        walked = g.walk_exit(bars, 0, 100.0, 101.0, None, "short", dtime(15, 55))
        self.assertEqual(walked["status"], "time_exit")
        self.assertAlmostEqual(walked["mfe"], 1.0)
        self.assertAlmostEqual(walked["mae"], 0.4)
        self.assertEqual(walked["risk"], 1.0)


class SourceAndPlan(unittest.TestCase):
    def tearDown(self):
        g._CACHE.clear()
        g._YV_CACHE.clear()

    def test_primary_grade_uses_sip_and_records_iex_sensitivity(self):
        sip = [
            bar("09:30", 100.5, 101.0, 100.2, 100.4),
            bar("09:31", 100.2, 100.3, 99.8, 99.9),
            bar("09:32", 99.5, 99.7, 99.2, 99.4),
            bar("09:33", 98.4, 98.6, 97.9, 98.1),
        ]
        iex = [
            bar("09:30", 101.0, 101.4, 100.6, 101.2),
            bar("09:45", 101.2, 101.8, 100.4, 101.5),
            bar("15:00", 100.8, 101.0, 100.2, 100.4),
        ]
        original = g.get_bars
        feeds = []

        def fake(sym, day, feed="sip"):
            feeds.append(feed)
            if feed == "sip":
                return sip, "alpaca_sip_1m", None
            if feed == "iex":
                return iex, "alpaca_iex_1m", None
            raise AssertionError(feed)

        g.get_bars = fake
        try:
            res, source = g.grade_candidate(short_cand(), DAY)
        finally:
            g.get_bars = original
        self.assertEqual(feeds, ["sip", "iex"])
        self.assertEqual(source, "alpaca_sip_1m")
        self.assertEqual(res["source"], "alpaca_sip_1m")
        self.assertTrue(res["triggered"])
        self.assertEqual(res["status"], "target")
        self.assertEqual(res["r"], 2.0)
        self.assertEqual(res["iex"]["triggered"], False)
        self.assertIsNone(res["iex"]["r_gross"])
        self.assertIsNone(res["iex"]["r_net"])
        self.assertEqual(set(res["iex"]), {"triggered", "r_gross", "r_net"})

    def test_fetch_alpaca_requests_the_named_feed(self):
        seen = []
        original = g.http_json
        saved = {name: os.environ.get(name) for name in ("ALPACA_API_KEY_ID", "ALPACA_API_SECRET_KEY")}
        os.environ["ALPACA_API_KEY_ID"] = "AKIATESTKEY1234"
        os.environ["ALPACA_API_SECRET_KEY"] = "SECRETTESTVALUE1234"

        def fake(url, params=None, headers=None, tries=3):
            seen.append(dict(params or {}))
            self.assertNotIn("AKIATESTKEY1234", url)
            self.assertNotIn("SECRETTESTVALUE1234", url)
            return {"bars": [{"t": "2026-12-10T14:30:00Z", "o": 100, "h": 101, "l": 99, "c": 100.5, "v": 10}]}

        g.http_json = fake
        try:
            bars = g.fetch_alpaca("TEST", DAY)
            self.assertEqual(seen[0]["feed"], "sip")
            self.assertEqual(len(bars), 1)
            seen.clear()
            g.fetch_alpaca("TEST", DAY, feed="iex")
            self.assertEqual(seen[0]["feed"], "iex")
        finally:
            g.http_json = original
            for name, value in saved.items():
                if value is None:
                    os.environ.pop(name, None)
                else:
                    os.environ[name] = value

    def test_sip_failure_does_not_fall_back_to_iex(self):
        iex = [bar("09:31", 100.2, 100.3, 99.8, 99.9)]
        original_fetch = g.fetch_alpaca
        original_yahoo = g.fetch_yahoo
        calls = []

        def fake_fetch(sym, day, feed="sip"):
            calls.append(feed)
            if feed == "sip":
                raise RuntimeError("sip unavailable")
            return iex

        def fake_yahoo(sym, day, interval="1m"):
            raise RuntimeError("yahoo unused")

        g.fetch_alpaca = fake_fetch
        g.fetch_yahoo = fake_yahoo
        g._CACHE.clear()
        g._YV_CACHE.clear()
        try:
            res, source = g.grade_candidate(short_cand(), DAY)
        finally:
            g.fetch_alpaca = original_fetch
            g.fetch_yahoo = original_yahoo
            g._CACHE.clear()
            g._YV_CACHE.clear()
        self.assertEqual(calls, ["sip", "iex"])
        self.assertEqual(source, "none")
        self.assertEqual(res["status"], "no_data")
        self.assertFalse(res["triggered"])
        self.assertIsNone(res["r"])
        self.assertNotIn("iex", res)
        self.assertNotEqual(res.get("source"), "alpaca_iex_1m")

    def test_iex_failure_records_no_grade(self):
        sip = [bar("09:31", 100.2, 100.3, 99.8, 99.9)]
        original_fetch = g.fetch_alpaca
        original_yahoo = g.fetch_yahoo

        def fake_fetch(sym, day, feed="sip"):
            if feed == "iex":
                raise RuntimeError("iex unavailable")
            return sip

        def fake_yahoo(sym, day, interval="1m"):
            return sip, "1m"

        g.fetch_alpaca = fake_fetch
        g.fetch_yahoo = fake_yahoo
        g._CACHE.clear()
        g._YV_CACHE.clear()
        try:
            res, source = g.grade_candidate(short_cand(), DAY)
        finally:
            g.fetch_alpaca = original_fetch
            g.fetch_yahoo = original_yahoo
            g._CACHE.clear()
            g._YV_CACHE.clear()
        self.assertEqual(source, "none")
        self.assertEqual(res["status"], "no_data")
        self.assertIsNone(res["entry"])
        self.assertNotIn("iex", res)

    def test_iex_sensitivity_totals_match_primary_shape(self):
        with tempfile.TemporaryDirectory() as tmp:
            day = {
                "session": DAY,
                "results": [
                    {
                        "ticker": "AAA", "side": "short", "setup": "s", "pick": True,
                        "setup_family": "break_below", "triggered": True, "r": 2.0, "r_net": 1.86,
                        "mfe_r": 2.1, "mae_r": 0.3,
                        "iex": {"triggered": True, "r_gross": -1.0, "r_net": -1.05},
                    },
                    {
                        "ticker": "BBB", "side": "short", "setup": "s", "pick": False,
                        "setup_family": "break_below", "triggered": False, "r": None, "r_net": None,
                        "mfe_r": None, "mae_r": None,
                        "iex": {"triggered": False, "r_gross": None, "r_net": None},
                    },
                ],
            }
            with open(os.path.join(tmp, DAY + ".json"), "w", encoding="utf-8") as fh:
                json.dump(day, fh)
            summary = g.build_summary(tmp)
        self.assertEqual(summary["overall"]["total_r"], 2.0)
        self.assertEqual(summary["feed"], "sip")
        self.assertEqual(summary["sensitivity_feed"], "iex")
        iex = summary["iex_sensitivity"]
        self.assertEqual(set(iex), {"overall", "picks", "non_picks", "by_setup", "by_side", "per_session"})
        self.assertEqual(iex["overall"]["count"], 2)
        self.assertEqual(iex["overall"]["triggered"], 1)
        self.assertEqual(iex["overall"]["total_r"], -1.0)
        self.assertEqual(iex["overall"]["total_r_net"], -1.05)
        self.assertEqual(iex["picks"]["total_r"], -1.0)
        self.assertEqual(iex["non_picks"]["triggered"], 0)

    def test_keys_are_env_only_and_redacted(self):
        with open(os.path.join(os.path.dirname(__file__), "grade_day_trades.py"), encoding="utf-8") as fh:
            text = fh.read()
        self.assertNotIn("/home/box", text)
        self.assertNotIn("alpaca.env", text)
        self.assertNotIn("APCA_API_BASE_URL", text)
        self.assertNotIn("/v2/orders", text)
        self.assertNotIn("paper-api.alpaca.markets", text)
        self.assertIn('feed="sip"', text)
        self.assertIn("alpaca_sip_1m", text)
        self.assertNotIn('feed="iex"', text)
        key = "AKIATESTKEY1234"
        secret = "SECRETTESTVALUE1234"
        saved = {name: os.environ.get(name) for name in ("ALPACA_API_KEY_ID", "ALPACA_API_SECRET_KEY")}
        os.environ["ALPACA_API_KEY_ID"] = "  " + key + "  "
        os.environ["ALPACA_API_SECRET_KEY"] = secret
        try:
            self.assertEqual(g.alpaca_keys(), (key, secret))
            blown = g.redact("fail " + key + " " + secret)
            self.assertNotIn(key, blown)
            self.assertNotIn(secret, blown)
            self.assertEqual(blown, "fail [redacted] [redacted]")
            for name in ("ALPACA_API_KEY_ID", "ALPACA_API_SECRET_KEY"):
                os.environ.pop(name, None)
            self.assertEqual(g.alpaca_keys(), (None, None))
        finally:
            for name, value in saved.items():
                if value is None:
                    os.environ.pop(name, None)
                else:
                    os.environ[name] = value
        self.assertEqual(g.alpaca_keys(), (None, None))

    def test_plan_skips_missing_closed_and_second_clock(self):
        def is_session(day):
            return day.weekday() < 5 and day.isoformat() != "2026-12-25"

        now = datetime(2026, 12, 15, 16, 30, tzinfo=g.ET)
        with tempfile.TemporaryDirectory() as tmp:
            ideas = os.path.join(tmp, "ideas")
            grades = os.path.join(tmp, "grades")
            os.makedirs(ideas)
            os.makedirs(grades)
            self.assertIn("not YYYY-MM-DD", g.plan_grade("12/15", ideas, grades, now, "schedule", is_session))
            self.assertIn("not an NYSE session", g.plan_grade("2026-12-13", ideas, grades, now, "schedule", is_session))
            self.assertIn("not an NYSE session", g.plan_grade("2026-12-25", ideas, grades, now, "workflow_dispatch", is_session))
            self.assertIn("no ideas file", g.plan_grade("2026-12-15", ideas, grades, now, "schedule", is_session))
            with open(os.path.join(ideas, "2026-12-15.json"), "w", encoding="utf-8") as fh:
                fh.write("{}\n")
            with open(os.path.join(ideas, "2026-12-16.json"), "w", encoding="utf-8") as fh:
                fh.write("{}\n")
            early = datetime(2026, 12, 15, 15, 30, tzinfo=g.ET)
            self.assertIn("still open", g.plan_grade("2026-12-15", ideas, grades, early, "schedule", is_session))
            self.assertIn("still open", g.plan_grade("2026-12-16", ideas, grades, now, "workflow_dispatch", is_session))
            self.assertEqual(g.plan_grade("2026-12-15", ideas, grades, now, "schedule", is_session), "")
            with open(os.path.join(grades, "2026-12-15.json"), "w", encoding="utf-8") as fh:
                fh.write("{}\n")
            self.assertIn("already graded", g.plan_grade("2026-12-15", ideas, grades, now, "schedule", is_session))
            self.assertEqual(g.plan_grade("2026-12-15", ideas, grades, now, "workflow_dispatch", is_session), "")

    def test_session_file_and_summary_name_the_feeds(self):
        with tempfile.TemporaryDirectory() as tmp:
            original = g.grade_candidate

            def fake(cand, session):
                res = {
                    "ticker": cand["ticker"],
                    "side": cand.get("side"),
                    "setup": cand.get("setup"),
                    "pick": bool(cand.get("pick")),
                    "setup_family": "break_below",
                    "triggered": True,
                    "r": 2.0,
                    "r_net": 1.86,
                    "mfe_r": 2.1,
                    "mae_r": 0.3,
                    "source": "alpaca_sip_1m",
                    "iex": {"triggered": False, "r_gross": None, "r_net": None},
                }
                return res, "alpaca_sip_1m"

            g.grade_candidate = fake
            try:
                out = g.grade_session(DAY, {"candidates": [short_cand()]}, "ideas/2026-12-10.json", tmp)
            finally:
                g.grade_candidate = original
            self.assertEqual(out["feed"], "sip")
            with open(os.path.join(tmp, DAY + ".json"), encoding="utf-8") as fh:
                saved = json.load(fh)
            self.assertEqual(saved["feed"], "sip")
            self.assertEqual(list(saved)[:2], ["session", "feed"])
            row = saved["results"][0]
            self.assertEqual(row["source"], "alpaca_sip_1m")
            self.assertEqual(set(row["iex"]), {"triggered", "r_gross", "r_net"})
            self.assertFalse(row["iex"]["triggered"])
            summary = g.build_summary(tmp)
        self.assertEqual(summary["feed"], "sip")
        self.assertEqual(summary["sensitivity_feed"], "iex")
        self.assertEqual(summary["overall"]["total_r"], 2.0)
        self.assertEqual(summary["iex_sensitivity"]["overall"]["triggered"], 0)


class BackfillFiles(unittest.TestCase):
    def test_layout_totals_and_public_words(self):
        sys.path.insert(0, os.path.join(ROOT, "stocks", "day-trade", "engine", "scripts"))
        import dtlib

        ideas = os.path.join(ROOT, "stocks", "day-trade", "ideas")
        grades = os.path.join(ROOT, "stocks", "day-trade", "grades")
        # These five sessions stay fixed while later dates and summary.json move.
        # Headline totals are the SIP grade. The IEX sensitivity line for the same
        # five sessions is the pre-SIP headline (4 triggered, -4.0R gross, -4.3R net).
        backfill = ["2026-12-09", "2026-12-10", "2026-12-11", "2026-12-14", "2026-12-15"]
        tmpdir = tempfile.TemporaryDirectory()
        self.addCleanup(tmpdir.cleanup)
        tmp_grades = tmpdir.name
        for day in backfill:
            src = os.path.join(grades, day + ".json")
            self.assertTrue(os.path.isfile(src), day)
            with open(src, "rb") as fin, open(os.path.join(tmp_grades, day + ".json"), "wb") as fout:
                fout.write(fin.read())
        summary = g.build_summary(tmp_grades)
        self.assertEqual(summary["sessions"], backfill)
        self.assertEqual(summary["feed"], "sip")
        self.assertEqual(summary["sensitivity_feed"], "iex")
        overall = summary["overall"]
        self.assertEqual(overall["count"], 9)
        self.assertEqual(overall["triggered"], 4)
        self.assertEqual(overall["wins"], 1)
        self.assertEqual(overall["losses"], 2)
        self.assertEqual(overall["scratches"], 1)
        self.assertEqual(overall["total_r"], 0.0)
        self.assertEqual(overall["total_r_net"], -0.56)
        iex = summary["iex_sensitivity"]["overall"]
        self.assertEqual(iex["count"], 9)
        self.assertEqual(iex["triggered"], 4)
        self.assertEqual(iex["wins"], 0)
        self.assertEqual(iex["losses"], 4)
        self.assertEqual(iex["total_r"], -4.0)
        self.assertEqual(iex["total_r_net"], -4.3)
        found = {}
        for name in sorted(os.listdir(tmp_grades)):
            with open(os.path.join(tmp_grades, name), encoding="utf-8") as fh:
                day = json.load(fh)
            self.assertEqual(day["feed"], "sip", name)
            for row in day["results"]:
                if row.get("ticker"):
                    found[row["ticker"]] = row
        self.assertEqual(found["SAIL"]["source"], "alpaca_sip_1m")
        self.assertEqual(found["SAIL"]["r_net"], -1.09)
        self.assertEqual(found["SAIL"]["iex"]["r_net"], -1.08)
        self.assertEqual(found["NAVN"]["r_net"], -1.06)
        self.assertEqual(found["ADBE"]["r"], 2.0)
        self.assertEqual(found["ADBE"]["r_net"], 1.71)
        self.assertEqual(found["ADBE"]["iex"]["r_net"], -1.10)
        self.assertEqual(found["RLAY"]["r"], 0.0)
        self.assertEqual(found["RLAY"]["r_net"], -0.12)
        self.assertEqual(found["RLAY"]["status"], "breakeven")
        self.assertEqual(found["RLAY"]["source"], "alpaca_sip_1m")
        self.assertEqual(found["RLAY"]["iex"]["r_gross"], -1.0)
        self.assertEqual(found["RLAY"]["iex"]["r_net"], -1.06)
        self.assertIn("raw", found["SAIL"])
        for name in os.listdir(grades):
            if len(name) == 15 and name.endswith(".json"):
                with open(os.path.join(grades, name), encoding="utf-8") as fh:
                    day = json.load(fh)
                self.assertEqual(day.get("feed"), "sip", name)
        with open(os.path.join(grades, "summary.json"), encoding="utf-8") as fh:
            committed = json.load(fh)
        self.assertEqual(committed["feed"], "sip")
        self.assertEqual(committed["sensitivity_feed"], "iex")
        for folder in (ideas, grades):
            for name in os.listdir(folder):
                with open(os.path.join(folder, name), encoding="utf-8") as fh:
                    text = fh.read()
                json.loads(text)
                self.assertIsNone(dtlib.public_blocked(text), name)

    def test_workflow_grades_once_and_does_not_touch_the_book(self):
        path = os.path.join(ROOT, ".github", "workflows", "grade-day-trades.yml")
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        crons = [line.strip() for line in text.splitlines() if "cron:" in line]
        self.assertEqual(crons, ["- cron: '30 20 * * 1-5'", "- cron: '30 21 * * 1-5'"])
        self.assertIn("group: day-trade-book", text)
        self.assertIn("cancel-in-progress: false", text)
        self.assertIn('git config user.name "mondosupreme-data-bot[bot]"', text)
        self.assertIn('git config user.email "367684800+mondosupreme-data-bot[bot]@users.noreply.github.com"', text)
        self.assertIn("git add stocks/day-trade/ideas stocks/day-trade/grades", text)
        self.assertIn("git pull --rebase origin main", text)
        self.assertIn("git push origin HEAD:main", text)
        self.assertIn("git ls-remote --exit-code --heads origin day-trade-ideas", text)
        self.assertIn('git checkout FETCH_HEAD -- "$path"', text)
        self.assertNotIn("git push origin day-trade-ideas", text)
        self.assertNotIn("checkout -b", text)
        self.assertNotIn("git add -A", text)
        self.assertNotIn("git add .", text)
        self.assertNotIn("book.json", text)
        self.assertNotIn("/v2/orders", text)
        self.assertIn("ALPACA_API_KEY_ID: ${{ secrets.ALPACA_API_KEY_ID }}", text)
        self.assertIn("ALPACA_API_SECRET_KEY: ${{ secrets.ALPACA_API_SECRET_KEY }}", text)
        self.assertIn("plan_grade", text)
        self.assertIn("dtlib.is_session", text)
        self.assertIn("permissions:\n  contents: read\n", text)
        self.assertNotIn("\n  contents: write\n", text)
        self.assertIn("permission-contents: write", text)


if __name__ == "__main__":
    unittest.main()
