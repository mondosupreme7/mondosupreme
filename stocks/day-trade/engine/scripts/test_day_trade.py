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


if __name__ == "__main__":
    unittest.main()
