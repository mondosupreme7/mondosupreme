#!/usr/bin/env python3
"""Clock gates, the public-word block, and the book.json shape. No network."""
import datetime, json, os, sys, tempfile, unittest
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dtlib as D
import export_public as E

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
                json.dump({"names": [{"symbol": "SMMT"}]}, handle)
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


class DayTradeWorkflowTest(unittest.TestCase):
    def test_marker_push_runs_the_scheduled_path(self):
        with open(DAY_TRADE_WORKFLOW, encoding="utf-8") as handle:
            text = handle.read()
        crons = [line.strip() for line in text.splitlines() if "cron:" in line]
        self.assertEqual(
            crons,
            [
                "- cron: '7,22,37,52 13-20 * * 1-5'",
                "- cron: '7,22 21 * * 1-5'",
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
        self.assertIn("git add stocks/day-trade/book.json stocks/day-trade/engine", text)
        self.assertNotIn("git add stocks/.rerun", text)
        self.assertGreaterEqual(text.count("steps.commit.outputs.changed == 'true'"), 3)
        self.assertIn("actions/deploy-pages@", text)
        marker = os.path.join(ROOT, "stocks", ".rerun", "day-trade")
        with open(marker, encoding="utf-8") as handle:
            body = handle.read()
        self.assertEqual(body.strip(), "placeholder")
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
