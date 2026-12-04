#!/usr/bin/env python3
"""Clock gates, the public-word block, and the book.json shape. No network."""
import datetime, json, os, sys, tempfile, unittest
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dtlib as D
import eod_review as review
import export_public as E
import intraday_step as step_mod
import shadow_log as shadow

ET = ZoneInfo("America/New_York")


def at(text):
    return datetime.datetime.fromisoformat(text).astimezone(ET)


class DayTradeTests(unittest.TestCase):
    def test_windows(self):
        self.assertEqual(D.due_steps(at("2026-11-30T09:00:00-05:00")), ["premarket"])
        self.assertEqual(D.due_steps(at("2026-11-30T09:45:00-05:00")), ["premarket", "intraday"])
        self.assertEqual(D.due_steps(at("2026-11-30T10:15:00-05:00")), ["intraday"])
        self.assertEqual(D.due_steps(at("2026-11-30T16:00:00-05:00")), ["intraday"])
        self.assertEqual(D.due_steps(at("2026-11-30T16:15:00-05:00")), ["eod"])
        self.assertEqual(D.due_steps(at("2026-11-30T08:00:00-05:00")), [])
        self.assertEqual(D.due_steps(at("2026-11-28T10:00:00-05:00")), [])
        self.assertEqual(D.due_steps(at("2026-11-26T10:00:00-05:00")), [])
        self.assertEqual(D.due_steps(at("2026-12-24T12:40:00-05:00")), ["intraday"])
        self.assertEqual(D.due_steps(at("2026-12-24T13:15:00-05:00")), ["eod"])
        self.assertEqual(D.due_steps(at("2026-12-24T14:00:00-05:00")), [])

    def test_blocked_words(self):
        for word in ("ETRADE", "E*TRADE", "Royal Caribbean", "buy RCL today", "Cody", "Brooks"):
            self.assertTrue(D.public_blocked(word), word)
        self.assertIsNone(D.public_blocked("SMMT paper book, not financial advice"))
        self.assertIsNone(D.public_blocked("ORCL is a ticker"))

    def test_export_shape(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "plans"))
            os.makedirs(os.path.join(tmp, "reviews"))
            ledger = {
                "account": {"startingEquity": 1000.0, "openedOn": "2026-11-30", "currency": "USD"},
                "balances": {"cash": 1000.0, "equity": 1000.0, "asOf": "2026-11-30T16:24:00-05:00"},
                "day": {"date": "2026-11-30", "trades": 0, "wins": 0, "losses": 0, "realizedPnl": 0.0,
                        "halted": False, "haltReason": None, "lastProcessedBarEt": "2026-11-30 3:59 PM ET", "blocked": []},
                "openPositions": [],
                "closedTrades": [],
                "dailyLog": [],
            }
            with open(os.path.join(tmp, "ledger.json"), "w") as handle:
                json.dump(ledger, handle)
            with open(os.path.join(tmp, "rules.md"), "w") as handle:
                handle.write("# Paper day-trade book — draft rules (v1.1)\n\nPaper only.\n")
            with open(os.path.join(tmp, "ledger.md"), "w") as handle:
                handle.write("Paper only.\n")
            with open(os.path.join(tmp, "watchlist.json"), "w") as handle:
                json.dump({"names": [{"symbol": "SMMT"}], "screenedOut": [{"symbol": "GAP", "gapPct": 1.0}]}, handle)
            with open(os.path.join(tmp, "plans", "2026-11-30.md"), "w") as handle:
                handle.write("# Day-trade plan fixture\n")
            with open(os.path.join(tmp, "reviews", "2026-11-30.md"), "w") as handle:
                handle.write("# Day-trade review fixture\n")
            dest = os.path.join(tmp, "book.json")
            previous = E.BASE
            E.BASE = tmp
            try:
                self.assertEqual(E.main(dest), 0)
                with open(dest) as handle:
                    book = json.load(handle)
            finally:
                E.BASE = previous
        for key in ("schemaVersion", "disclaimer", "rulesVersion", "rulesSummary", "balances", "today",
                    "openPositions", "closedTrades", "dailyLog", "watchlist", "latestPlan", "latestReview"):
            self.assertIn(key, book)
        self.assertEqual(book["schemaVersion"], 1)
        self.assertEqual(book["balances"]["equity"], 1000.0)
        self.assertEqual(book["balances"]["cash"], 1000.0)
        self.assertEqual(book["today"]["trades"], 0)
        self.assertEqual(book["rulesVersion"], "1.1")
        self.assertIn("not financial advice", book["disclaimer"])
        self.assertIn("no claim these setups make money", book["disclaimer"])
        self.assertEqual(book["watchlist"]["names"][0]["symbol"], "SMMT")
        self.assertTrue(book["latestPlan"]["markdown"].startswith("# Day-trade plan"))
        self.assertIsNone(D.public_blocked(json.dumps(book)))
        self.assertNotIn("screenedOut", book["watchlist"])


def bar(hour, minute, open_, high, low, close, volume=10000):
    moment = datetime.datetime(2026, 12, 3, hour, minute, tzinfo=ET)
    return {"dt": moment, "t": int(moment.timestamp()), "o": open_, "h": high, "l": low, "c": close, "v": volume}


def session_orb():
    """A 9:30 range and a 9:35 break that stays above the stop into the close."""
    bars = [bar(9, 30, 100.0, 100.40, 99.80, 100.20)]
    bars.append(bar(9, 35, 100.30, 100.60, 100.20, 100.50))
    price = 100.50
    hour, minute = 9, 40
    while (hour, minute) <= (15, 55):
        price += 0.02
        bars.append(bar(hour, minute, price - 0.05, price + 0.05, price - 0.08, price))
        minute += 5
        if minute >= 60:
            hour += 1
            minute = 0
    return bars


class ShadowTests(unittest.TestCase):
    def test_blocked_gap_risk_and_max_positions_use_live_thresholds(self):
        bars = session_orb()
        wide = [bar(9, 30, 100, 102.0, 99.5, 101.0), bar(9, 35, 101.2, 102.2, 101.0, 101.8)]
        wide += [bar(10, 0, 101.8, 102.0, 101.5, 101.9)]
        spy = [dict(item, c=item["c"]) for item in bars]
        names = [
            {"symbol": "AAA", "gapPct": 4.0, "rvol": 3.0, "prevClose": 96.0, "rule201PrevDay": False},
            {"symbol": "BBB", "gapPct": 4.0, "rvol": 3.0, "prevClose": 96.0, "rule201PrevDay": False},
            {"symbol": "CCC", "gapPct": 4.0, "rvol": 3.0, "prevClose": 96.0, "rule201PrevDay": False},
        ]
        screened = [{"symbol": "GAP", "gapPct": 1.0, "rvol": 1.1, "prevClose": 99.0, "rule201PrevDay": False}]
        rows = shadow.measure_day(
            "2026-12-03",
            {"AAA": bars, "BBB": bars, "CCC": bars, "GAP": bars, "SPY": spy, "RCL": bars},
            names,
            screened,
            [],
            {"priorTrendUp": True},
            1000.0,
        )
        wide_rows = shadow.measure_day(
            "2026-12-03",
            {"WIDE": wide, "SPY": spy},
            [{"symbol": "WIDE", "gapPct": 5.0, "rvol": 3.0, "prevClose": 96.0, "rule201PrevDay": False}],
            [],
            [],
            {"priorTrendUp": True},
            1000.0,
        )
        wide_hit = next(row for row in wide_rows if row["symbol"] == "WIDE" and row["variant"] == "risk_cap")
        self.assertIn("too wide", wide_hit["reason"])
        by_symbol = {(row["symbol"], row["variant"]): row for row in rows}
        self.assertIn(("GAP", "gap_rvol"), by_symbol)
        self.assertEqual(by_symbol[("GAP", "gap_rvol")]["reason"], "failed gap/RVOL")
        self.assertGreater(by_symbol[("GAP", "gap_rvol")]["entry"], by_symbol[("GAP", "gap_rvol")]["stop"])
        self.assertEqual(by_symbol[("GAP", "gap_rvol")]["exitReason"], "close")
        self.assertNotIn(("RCL", "gap_rvol"), by_symbol)
        self.assertNotIn(("RCL", "vwap_reclaim"), by_symbol)
        blocked_max = [row for row in rows if row["variant"] == "max_positions"]
        self.assertEqual(len(blocked_max), 1)
        self.assertEqual(blocked_max[0]["symbol"], "CCC")
        taken = [row["symbol"] for row in rows if row["symbol"] in {"AAA", "BBB", "CCC"} and row["variant"] not in {"vwap_reclaim"}]
        self.assertEqual(taken, ["CCC"])

    def test_no_cap_keeps_the_move_past_2r_and_vwap_reclaim_is_shadow_only(self):
        bars = [bar(9, 30, 100, 100.2, 99.0, 99.2, 5000), bar(9, 35, 99.2, 99.4, 98.0, 98.4, 5000)]
        bars.append(bar(9, 40, 98.4, 100.2, 98.1, 100.0, 8000))
        bars.append(bar(9, 45, 100.0, 103.5, 99.6, 103.2, 4000))
        trade = {
            "date": "2026-12-03",
            "symbol": "AAA",
            "side": "long",
            "entry": 100.0,
            "plannedStop": 99.0,
            "stop": 100.0,
            "target": 102.0,
            "openedAt": "2026-12-03T09:45:00-05:00",
        }
        rows = shadow.measure_day("2026-12-03", {"AAA": bars}, [], [], [trade], {"priorTrendUp": True}, 1000.0)
        no_cap = next(row for row in rows if row["variant"] == "no_cap")
        self.assertEqual(no_cap["entry"], 100.0)
        self.assertEqual(no_cap["stop"], 99.0)
        self.assertEqual(no_cap["exitReason"], "close")
        self.assertGreater(no_cap["r"], 2.0)
        reclaim = next(row for row in rows if row["variant"] == "vwap_reclaim" and row["side"] == "long")
        self.assertEqual(reclaim["reason"], "shadow only")
        self.assertAlmostEqual(reclaim["stop"], 98.1, places=4)
        self.assertNotEqual(D.R["target_r"], 0)
        self.assertEqual(D.R["min_gap_pct"], 3.0)
        self.assertEqual(D.R["min_rvol"], 2.0)
        self.assertEqual(D.R["risk_pct"], 0.02)

    def test_summary_does_not_promote(self):
        signals = [{"date": "2026-12-03", "variant": "vwap_reclaim", "r": 0.4} for _ in range(60)]
        summary = shadow.summarize(signals)
        stats = summary["byVariant"]["vwap_reclaim"]
        self.assertEqual(stats["count"], 60)
        self.assertGreater(stats["ciLow"], 0)
        self.assertFalse(stats["meetsPromotionBar"])
        self.assertEqual(summary["promotion"]["promoted"], [])
        self.assertIn("60", summary["promotion"]["rule"])
        self.assertIn("above 0", summary["promotion"]["rule"])
        document = shadow.merge_day(None, "2026-12-03", signals[:1])
        again = shadow.merge_day(document, "2026-12-03", signals[:1])
        self.assertEqual(len(again["signals"]), 1)
        self.assertIsNone(D.public_blocked(json.dumps(again)))


def one_minute(hour, minute, open_, high, low, close, volume=20000):
    moment = datetime.datetime(2026, 12, 4, hour, minute, tzinfo=ET)
    return {"dt": moment, "t": int(moment.timestamp()), "o": open_, "h": high, "l": low, "c": close, "v": volume}


class DuplicateTriggerTest(unittest.TestCase):
    def test_second_intraday_step_does_not_open_a_second_entry(self):
        aaa = []
        spy = []
        for offset in range(90):
            hour, minute = divmod(9 * 60 + 30 + offset, 60)
            if offset < 5:
                aaa.append(one_minute(hour, minute, 100.10, 100.40, 100.00, 100.20))
            elif offset == 5:
                aaa.append(one_minute(hour, minute, 100.30, 100.70, 100.25, 100.55))
            else:
                aaa.append(one_minute(hour, minute, 100.50, 100.80, 100.30, 100.60))
            base = 500 + offset * 0.15
            spy.append(one_minute(hour, minute, base, base + 0.10, base - 0.05, base + 0.08))

        def chart(sym, interval="1m", rng="5d", prepost=False):
            return {}, {"AAA": aaa, "SPY": spy}[sym]

        with tempfile.TemporaryDirectory() as tmp:
            os.environ["BUYS_FEED_PATH"] = os.path.join(tmp, "buys.json")
            ledger = {
                "account": {
                    "startingEquity": 1000.0,
                    "openedOn": "2026-11-30",
                    "currency": "USD",
                    "createdAt": "2026-12-04T08:00:00-05:00",
                },
                "balances": {
                    "cash": 1000.0, "equity": 1000.0, "openNotional": 0, "buyingPower": 4000.0,
                    "versusStartUsd": 0.0, "versusStartPct": 0.0,
                    "asOf": "2026-12-04T08:00:00-05:00", "asOfEt": "2026-12-04 8:00 AM ET",
                },
                "openPositions": [], "closedTrades": [], "events": [], "dailyLog": [],
            }
            watch = {
                "date": "2026-12-04", "phase": "open", "spy": {"priorTrendUp": True},
                "names": [{"symbol": "AAA", "gapPct": 4.0, "rvol": 3.0, "prevClose": 96.0, "rule201PrevDay": False}],
            }
            previous = (D.LEDGER, D.WATCHLIST, D.BOOK, D.chart)
            D.LEDGER = os.path.join(tmp, "ledger.json")
            D.WATCHLIST = os.path.join(tmp, "watchlist.json")
            D.BOOK = tmp
            D.chart = chart
            D.save_json(D.LEDGER, ledger)
            D.save_json(D.WATCHLIST, watch)
            try:
                first = step_mod.step(at("2026-12-04T10:15:00-05:00"))
                self.assertEqual([event["type"] for event in first], ["entry"])
                self.assertEqual(first[0]["symbol"], "AAA")
                saved = D.load_json(D.LEDGER)
                self.assertEqual(len(saved["openPositions"]), 1)
                self.assertEqual(saved["day"]["trades"], 1)
                second = step_mod.step(at("2026-12-04T10:40:00-05:00"))
                self.assertEqual(second, [])
                saved["day"]["lastProcessedTs"] = None
                D.save_json(D.LEDGER, saved)
                third = step_mod.step(at("2026-12-04T10:45:00-05:00"))
                self.assertFalse(any(event["type"] == "entry" for event in third))
                saved = D.load_json(D.LEDGER)
                entries = [event for event in saved["events"] if event["type"] == "entry"]
                self.assertEqual(len(entries), 1)
                self.assertEqual(len(saved["openPositions"]), 1)
                self.assertEqual(saved["day"]["tradedSymbols"], ["AAA"])
                with open(os.environ["BUYS_FEED_PATH"], encoding="utf-8") as handle:
                    feed = json.load(handle)
                self.assertEqual(len(feed["recent"]), 1)
                self.assertEqual(feed["recent"][0]["symbol"], "AAA")
            finally:
                D.LEDGER, D.WATCHLIST, D.BOOK, D.chart = previous
                os.environ.pop("BUYS_FEED_PATH", None)


ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
DAY_TRADE_WORKFLOW = os.path.join(ROOT, ".github", "workflows", "day-trade.yml")


def paths_under(text, heading):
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


def job_if(text, job):
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if line != f"  {job}:":
            continue
        for nxt in lines[index + 1:index + 8]:
            stripped = nxt.strip()
            if stripped.startswith("if:"):
                return stripped[len("if:"):].strip()
        raise AssertionError(job + " has no if")
    raise AssertionError(job)


class RecordedReviewTest(unittest.TestCase):
    def _book(self, tmp, watch_date):
        ledger = {
            "account": {"startingEquity": 1000.0, "openedOn": "2026-11-30", "currency": "USD", "createdAt": "2026-11-30T08:00:00-05:00"},
            "balances": {"cash": 1010.0, "equity": 1010.0, "openNotional": 0, "buyingPower": 4040.0,
                         "versusStartUsd": 10.0, "versusStartPct": 1.0, "asOf": "2026-12-03T16:00:00-05:00", "asOfEt": "2026-12-03 4:00 PM ET"},
            "day": {"date": "2026-12-03", "startEquity": 1000.0, "blocked": [], "halted": False, "maxConcurrent": 1},
            "openPositions": [],
            "closedTrades": [{
                "symbol": "AAA", "side": "long", "setup": "ORB", "qty": 10, "date": "2026-12-03",
                "openedEt": "2026-12-03 9:40 AM ET", "openedAt": "2026-12-03T09:40:00-05:00", "planned": True,
                "trigger": 100.0, "entry": 100.05, "riskUsd": 19.0, "plannedRiskUsd": 20.0,
                "stop": 99.0, "plannedStop": 99.0, "exitReason": "target 2R", "exit": 102.15, "exitAt": "2026-12-03T10:10:00-05:00",
                "exitEt": "2026-12-03 10:10 AM ET", "initialRiskPerShare": 1.05, "pnl": 21.0, "r": 2.0,
            }],
            "events": [],
            "dailyLog": [],
        }
        watch = {"date": watch_date, "names": [{"symbol": "AAA"}]}
        D.save_json(os.path.join(tmp, "ledger.json"), ledger)
        D.save_json(os.path.join(tmp, "watchlist.json"), watch)

    def test_backfill_grades_stored_trades_and_does_not_add_one(self):
        def explode(*_args, **_kwargs):
            raise AssertionError("backfill must not replay the session")

        with tempfile.TemporaryDirectory() as tmp:
            self._book(tmp, "2026-12-03")
            previous = (D.LEDGER, D.WATCHLIST, D.BOOK, step_mod.step)
            D.LEDGER = os.path.join(tmp, "ledger.json")
            D.WATCHLIST = os.path.join(tmp, "watchlist.json")
            D.BOOK = tmp
            step_mod.step = explode
            try:
                self.assertEqual(review.review_recorded("2026-12-03"), 0)
                saved = D.load_json(D.LEDGER)
                self.assertEqual(len(saved["closedTrades"]), 1)
                self.assertEqual(saved["openPositions"], [])
                self.assertEqual(saved["balances"]["cash"], 1010.0)
                self.assertEqual(len([e for e in saved["events"] if e["type"] == "eod_review"]), 1)
                review_path = os.path.join(tmp, "reviews", "2026-12-03.md")
                with open(review_path, encoding="utf-8") as handle:
                    text = handle.read()
                self.assertIn("AAA", text)
                self.assertIn("No bars were replayed", text)
                self.assertEqual(review.review_recorded("2026-12-03"), 0)
                saved = D.load_json(D.LEDGER)
                self.assertEqual(len([e for e in saved["events"] if e["type"] == "eod_review"]), 1)
                self.assertEqual(len(saved["closedTrades"]), 1)
            finally:
                D.LEDGER, D.WATCHLIST, D.BOOK, step_mod.step = previous

    def test_backfill_refuses_without_that_days_watchlist(self):
        with tempfile.TemporaryDirectory() as tmp:
            self._book(tmp, "2026-12-04")
            previous = (D.LEDGER, D.WATCHLIST, D.BOOK)
            D.LEDGER = os.path.join(tmp, "ledger.json")
            D.WATCHLIST = os.path.join(tmp, "watchlist.json")
            D.BOOK = tmp
            try:
                self.assertEqual(review.review_recorded("2026-12-03"), 0)
                saved = D.load_json(D.LEDGER)
                self.assertEqual(saved["events"], [])
                self.assertEqual(saved["dailyLog"], [])
                self.assertFalse(os.path.exists(os.path.join(tmp, "reviews", "2026-12-03.md")))
                self.assertEqual(len(saved["closedTrades"]), 1)
            finally:
                D.LEDGER, D.WATCHLIST, D.BOOK = previous


class DayTradeWorkflowTest(unittest.TestCase):
    def test_marker_push_runs_the_scheduled_path(self):
        with open(DAY_TRADE_WORKFLOW, encoding="utf-8") as handle:
            text = handle.read()
        crons = [line.strip() for line in text.splitlines() if "cron:" in line]
        self.assertEqual(
            crons,
            [
                "- cron: '11 13 * * 1-5'",
                "- cron: '41 13 * * 1-5'",
                "- cron: '53 13 * * 1-5'",
                "- cron: '17 14 * * 1-5'",
                "- cron: '47 14 * * 1-5'",
                "- cron: '53 14 * * 1-5'",
                "- cron: '23 15 * * 1-5'",
                "- cron: '53 15 * * 1-5'",
                "- cron: '17 17 * * 1-5'",
                "- cron: '17 18 * * 1-5'",
                "- cron: '19 19 * * 1-5'",
                "- cron: '11 20 * * 1-5'",
                "- cron: '29 20 * * 1-5'",
                "- cron: '43 20 * * 1-5'",
                "- cron: '7,22 21 * * 1-5'",
                "- cron: '11 21 * * 1-5'",
                "- cron: '29 21 * * 1-5'",
                "- cron: '43 21 * * 1-5'",
            ],
        )
        self.assertIn("\n  workflow_dispatch:\n", text)
        self.assertIn("default: auto", text)
        self.assertEqual(
            paths_under(text, "  pull_request:"),
            ["stocks/day-trade/**", ".github/workflows/day-trade.yml"],
        )
        self.assertEqual(paths_under(text, "  push:"), ["stocks/.rerun/day-trade"])
        self.assertEqual(
            job_if(text, "trade"),
            "github.event_name == 'schedule' || github.event_name == 'workflow_dispatch' || github.event_name == 'push'",
        )
        test_if = job_if(text, "test")
        for event in ("pull_request", "schedule", "workflow_dispatch", "push"):
            self.assertIn(f"github.event_name == '{event}'", test_if)
        self.assertIn("DT_STEP: ${{ github.event.inputs.step || 'auto' }}", text)
        self.assertIn("DT_REVIEW_DATE: ${{ github.event.inputs.review_date || '' }}", text)
        self.assertIn(
            "git add stocks/day-trade/book.json stocks/day-trade/engine stocks/buys.json",
            text,
        )
        self.assertIn("git add stocks/day-trade/shadow.json", text)
        self.assertIn("[ -f stocks/day-trade/shadow.json ]", text)
        self.assertNotIn("git add stocks/.rerun", text)
        self.assertGreaterEqual(text.count("steps.commit.outputs.changed == 'true'"), 2)
        self.assertIn("id: pages", text)
        self.assertIn("if: steps.pages.outcome == 'success'", text)
        self.assertEqual(job_if(text, "deploy"), "needs.trade.outputs.uploaded == 'true'")
        self.assertIn("group: pages", text)
        self.assertIn("actions/deploy-pages@", text)
        marker = os.path.join(ROOT, "stocks", ".rerun", "day-trade")
        with open(marker, encoding="utf-8") as handle:
            body = handle.read()
        self.assertEqual(body.strip(), "2026-12-04T19:24:47Z")
        self.assertTrue(body.endswith("\n"))

    def test_book_code_does_not_write_the_rerun_marker(self):
        engine = os.path.join(ROOT, "stocks", "day-trade", "engine")
        seen = False
        for dirpath, _, names in os.walk(engine):
            for name in names:
                if name == "test_day_trade.py" or not name.endswith((".py", ".md", ".json", ".txt")):
                    continue
                seen = True
                path = os.path.join(dirpath, name)
                with open(path, encoding="utf-8") as handle:
                    self.assertNotIn(".rerun", handle.read(), path)
        self.assertTrue(seen)
        rerun = os.path.join(ROOT, "stocks", ".rerun")
        for name in os.listdir(rerun):
            with open(os.path.join(rerun, name), encoding="utf-8") as handle:
                self.assertIsNone(D.public_blocked(handle.read()), name)


if __name__ == "__main__":
    unittest.main()
