#!/usr/bin/env python3
"""Clock gates, the public-word block, and the book.json shape. No network."""
import datetime, io, json, os, sys, tempfile, unittest
from contextlib import redirect_stdout
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dtlib as D
import eod_review as review
import export_public as E
import intraday_step as step_mod
import premarket_plan as plan
import shadow_log as shadow

ET = ZoneInfo("America/New_York")


def at(text):
    return datetime.datetime.fromisoformat(text).astimezone(ET)


def daily_fixture(last=100.0):
    """Eighty weekday daily bars in an uptrend so 10-week and 20-day averages agree."""
    bars = []
    day = datetime.datetime(2026, 8, 3, 16, 0, tzinfo=ET)
    price = float(last) - 20.0
    while len(bars) < 80:
        if day.weekday() < 5:
            bars.append({
                "dt": day, "t": int(day.timestamp()),
                "o": price, "h": price + 0.4, "l": price - 0.4, "c": price, "v": 1_000_000,
            })
            price += 0.25
        day += datetime.timedelta(days=1)
    return bars


def with_daily(chart):
    def wrapped(sym, interval="1m", rng="5d", prepost=False):
        if interval == "1d":
            return {}, daily_fixture()
        return chart(sym, interval, rng, prepost)
    return wrapped


SIZING = {
    "riskPct": 0.005,
    "buyingPowerMultiple": 1,
    "effectiveFrom": "2026-12-11",
    "cashOnly": True,
    "priorRiskPct": 0.005,
    "priorBuyingPowerMultiple": 1,
}


class FreshnessGateTests(unittest.TestCase):
    def test_empty_daily_bars_fail_closed(self):
        import data_freshness
        with self.assertRaises(data_freshness.FreshnessError):
            data_freshness.gate_daily_bars([], at("2026-12-18T16:20:00-05:00"), label="SPY")

    def test_stale_daily_bar_fails_closed(self):
        import data_freshness
        bars = [{"time": int(at("2026-12-11T16:00:00-05:00").timestamp()), "close": 100.0}]
        with self.assertRaises(data_freshness.FreshnessError):
            data_freshness.gate_daily_bars(bars, at("2026-12-18T16:20:00-05:00"), label="SPY")

    def test_chart_rejects_an_empty_series(self):
        def empty(_sym, _interval, _rng, _prepost):
            return {}, []
        with self.assertRaises(D.DataError):
            D.chart("SPY", "1d", "3mo", yahoo_fetch=empty)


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
        self.assertIn("0.5% of equity", " ".join(book["rulesSummary"]))
        self.assertIn("cash only", " ".join(book["rulesSummary"]).lower())
        self.assertNotIn("4x", " ".join(book["rulesSummary"]).lower())
        self.assertIn("entryGate", book)
        gate = book["entryGate"]
        self.assertFalse(gate["entriesPaused"])
        self.assertFalse(gate["drawdownBlocked"])
        self.assertEqual(gate["peakEquity"], 1000.0)
        self.assertEqual(gate["liveMeanR"]["ciLow"], -0.062)
        self.assertIn("v1.1", gate["liveMeanR"]["ciLowSource"])
        self.assertFalse(gate["liveMeanR"]["belowBound"])
        self.assertFalse(gate["liveMeanR"]["blocksEntries"])
        self.assertIn("no edge found", book["disclaimer"].lower())

    def test_half_percent_cash_sizing_reads_the_ledger(self):
        ledger = D.load_json(D.LEDGER)
        before = D.sizing_policy(ledger, datetime.date(2026, 12, 10))
        after = D.sizing_policy(ledger, datetime.date(2026, 12, 11))
        self.assertEqual(before["risk_pct"], ledger["sizing"]["priorRiskPct"])
        self.assertEqual(before["risk_pct"], 0.02)
        self.assertEqual(before["bp_multiple"], 4.0)
        self.assertEqual(after["risk_pct"], ledger["sizing"]["riskPct"])
        self.assertEqual(after["risk_pct"], 0.005)
        self.assertEqual(after["bp_multiple"], ledger["sizing"]["buyingPowerMultiple"])
        self.assertEqual(after["bp_multiple"], 1)
        self.assertEqual(ledger["balances"]["buyingPowerMultiple"], 1)
        self.assertEqual(ledger["balances"]["cash"], ledger["balances"]["equity"])
        self.assertEqual(ledger["balances"]["buyingPower"], ledger["balances"]["cash"])
        self.assertEqual(D.R["risk_pct"], 0.02)

        # floor(0.005 * 10000 / 10) = 5. Notional $100 is inside the cash.
        qty, why = D.size_position(10000, 20, 10, 10000, 0, after)
        self.assertEqual(qty, 5)
        self.assertIsNone(why)
        self.assertEqual(qty * 20, 100)

        # Cash cap binds. Risk wants 5 shares ($100); $50 cash buys 2.
        capped, why = D.size_position(10000, 20, 10, 50, 0, after)
        self.assertEqual(capped, 2)
        self.assertIsNone(why)
        self.assertLessEqual(capped * 20, 50)

        # No leverage. A 4x book would buy 80 shares ($4,000). Cash stops at 20 ($1,000).
        tight, why = D.size_position(1000, 50, 0.10, 1000, 0, after)
        self.assertEqual(tight, 20)
        self.assertEqual(tight * 50, 1000)
        self.assertIsNone(why)
        old = D.sizing_policy({"sizing": {
            "riskPct": 0.005, "buyingPowerMultiple": 1, "effectiveFrom": "2026-12-11",
            "priorRiskPct": 0.02, "priorBuyingPowerMultiple": 4,
        }}, datetime.date(2026, 12, 10))
        leveraged, _why = D.size_position(1000, 50, 0.10, 1000, 0, old)
        self.assertEqual(leveraged, 80)
        self.assertGreater(leveraged * 50, 1000)

        # The percent is the ledger field, not a constant in the formula.
        custom = D.sizing_policy({"sizing": {
            "riskPct": 0.01, "buyingPowerMultiple": 1, "effectiveFrom": "2026-12-11",
        }}, datetime.date(2026, 12, 11))
        self.assertEqual(custom["risk_pct"], 0.01)
        wider, _why = D.size_position(10000, 20, 10, 10000, 0, custom)
        self.assertEqual(wider, 10)

        zero, why = D.size_position(1000, 200, 100, 1000, 0, after)
        self.assertEqual(zero, 0)
        self.assertEqual(why, "skipped: size rounds to 0 shares")
        cash_zero, why = D.size_position(10000, 20, 10, 0, 0, after)
        self.assertEqual(cash_zero, 0)
        self.assertIn("available cash", why)
        self.assertIn("0 shares", why)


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
        self.assertEqual(D.sizing_policy(D.load_json(D.LEDGER), "2026-12-03")["risk_pct"], 0.02)
        self.assertEqual(D.sizing_policy(D.load_json(D.LEDGER), "2026-12-11")["risk_pct"], 0.005)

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

    def test_vwap_reclaim_scores_a_known_win_and_a_known_loss(self):
        # Equal volume, so the reclaim bar is hand-checkable. The stop is that
        # bar's extreme. The next bar decides the outcome. The signal bar's own
        # low or high must not count as the stop.
        long_win = [
            bar(9, 30, 10, 10, 10, 10, 1000),
            bar(9, 35, 10, 10.5, 9.5, 10.2, 1000),
            bar(9, 40, 10.2, 10.8, 10.0, 10.6, 1000),
        ]
        long_loss = [
            bar(9, 30, 10, 10, 10, 10, 1000),
            bar(9, 35, 10, 10.5, 9.5, 10.2, 1000),
            bar(9, 40, 10.0, 10.4, 9.4, 10.3, 1000),
        ]
        short_win = [
            bar(9, 30, 10, 10, 10, 10, 1000),
            bar(9, 35, 10, 10.5, 9.6, 9.7, 1000),
            bar(9, 40, 9.7, 9.9, 9.2, 9.3, 1000),
        ]
        short_loss = [
            bar(9, 30, 10, 10, 10, 10, 1000),
            bar(9, 35, 10, 10.5, 9.6, 9.7, 1000),
            bar(9, 40, 10.0, 10.6, 9.8, 9.9, 1000),
        ]
        rows = shadow.measure_day(
            "2026-12-03",
            {"WIN": long_win, "LOSS": long_loss, "SWIN": short_win, "SLOSS": short_loss},
            [], [], [], {"priorTrendUp": True}, 1000.0,
        )
        by_key = {(row["symbol"], row["side"]): row for row in rows if row["variant"] == "vwap_reclaim"}
        self.assertEqual(set(by_key), {("WIN", "long"), ("LOSS", "long"), ("SWIN", "short"), ("SLOSS", "short")})
        winner = by_key[("WIN", "long")]
        loser = by_key[("LOSS", "long")]
        short_winner = by_key[("SWIN", "short")]
        short_loser = by_key[("SLOSS", "short")]
        self.assertEqual(winner["reason"], "shadow only")
        self.assertEqual(winner["exitReason"], "close")
        self.assertEqual(winner["entry"], 10.2051)
        self.assertEqual(winner["stop"], 9.5)
        self.assertEqual(winner["exit"], 10.5947)
        self.assertEqual(winner["r"], 0.5525)
        self.assertGreater(winner["exit"], winner["entry"])
        self.assertEqual(loser["exitReason"], "stop")
        self.assertEqual(loser["entry"], 10.2051)
        self.assertEqual(loser["stop"], 9.5)
        self.assertEqual(loser["exit"], 9.4953)
        self.assertEqual(loser["r"], -1.0067)
        self.assertLess(loser["exit"], loser["entry"])
        self.assertEqual(short_winner["exitReason"], "close")
        self.assertEqual(short_winner["entry"], 9.6951)
        self.assertEqual(short_winner["stop"], 10.5)
        self.assertEqual(short_winner["exit"], 9.3047)
        self.assertEqual(short_winner["r"], 0.4851)
        self.assertLess(short_winner["exit"], short_winner["entry"])
        self.assertEqual(short_loser["exitReason"], "stop")
        self.assertEqual(short_loser["entry"], 9.6951)
        self.assertEqual(short_loser["stop"], 10.5)
        self.assertEqual(short_loser["exit"], 10.5053)
        self.assertEqual(short_loser["r"], -1.0066)
        self.assertGreater(short_loser["exit"], short_loser["entry"])
        stale = {
            "date": "2026-12-07", "symbol": "ZZZ", "side": "long", "variant": "vwap_reclaim",
            "reason": "shadow only", "entry": 10.0, "stop": 9.0, "exit": 8.9, "exitReason": "stop", "r": -1.1,
        }
        other = {
            "date": "2026-12-03", "symbol": "GAP", "side": "long", "variant": "gap_rvol",
            "reason": "failed gap/RVOL", "entry": 1.0, "stop": 0.5, "exit": 0.9, "exitReason": "close", "r": -0.0778,
        }
        rescored = shadow.rescore_vwap(
            {"signals": [stale, other, dict(winner, symbol="WIN", date="2026-12-03")]},
            {"2026-12-03": {"WIN": long_win}},
        )
        kept = [row for row in rescored["signals"] if row["symbol"] == "ZZZ"]
        self.assertEqual(kept, [stale])
        gap = [row for row in rescored["signals"] if row["variant"] == "gap_rvol"]
        self.assertEqual(gap, [other])
        fixed = next(row for row in rescored["signals"] if row["symbol"] == "WIN")
        self.assertEqual(fixed["r"], 0.5525)
        self.assertEqual(fixed["exitReason"], "close")
        self.assertNotEqual(D.R["target_r"], 0)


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
                aaa.append(one_minute(hour, minute, 100.10, 101.20, 99.00, 100.20))
            elif offset == 5:
                aaa.append(one_minute(hour, minute, 101.10, 101.70, 101.05, 101.40))
            else:
                aaa.append(one_minute(hour, minute, 101.40, 101.80, 101.20, 101.50))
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
                "sizing": dict(SIZING),
            }
            watch = {
                "date": "2026-12-04", "phase": "open", "spy": {"priorTrendUp": True},
                "names": [{"symbol": "AAA", "gapPct": 4.0, "rvol": 3.0, "prevClose": 96.0, "rule201PrevDay": False}],
            }
            previous = (D.LEDGER, D.WATCHLIST, D.BOOK, D.chart)
            D.LEDGER = os.path.join(tmp, "ledger.json")
            D.WATCHLIST = os.path.join(tmp, "watchlist.json")
            D.BOOK = tmp
            D.chart = with_daily(chart)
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


def session_minutes(day, build):
    bars = []
    for offset in range(390):
        hour, minute = divmod(9 * 60 + 30 + offset, 60)
        bars.append(build(day, hour, minute, offset))
    return bars


def minute_bar(day, hour, minute, open_, high, low, close, volume=20000):
    moment = datetime.datetime(day.year, day.month, day.day, hour, minute, tzinfo=ET)
    return {"dt": moment, "t": int(moment.timestamp()), "o": open_, "h": high, "l": low, "c": close, "v": volume}


class CloseReviewRepeatTest(unittest.TestCase):
    def test_second_and_third_close_review_match_the_first(self):
        day = datetime.date(2026, 12, 4)
        for slot in ("2026-12-04T16:10:00-05:00", "2026-12-04T16:20:00-05:00", "2026-12-04T16:35:00-05:00"):
            self.assertEqual(D.due_steps(at(slot)), ["eod"])

        def aaa(_day, hour, minute, _offset):
            return minute_bar(_day, hour, minute, 100.10, 100.20, 100.00, 100.12)

        def bbb(_day, hour, minute, offset):
            if offset < 5:
                return minute_bar(_day, hour, minute, 50.0, 50.60, 49.40, 50.10)
            if offset == 5:
                return minute_bar(_day, hour, minute, 50.55, 51.10, 50.50, 50.90)
            return minute_bar(_day, hour, minute, 50.90, 51.20, 50.70, 51.00)

        def spy(_day, hour, minute, offset):
            base = 500 + offset * 0.01
            return minute_bar(_day, hour, minute, base, base + 0.05, base - 0.02, base + 0.03)

        bars = {"AAA": session_minutes(day, aaa), "BBB": session_minutes(day, bbb), "SPY": session_minutes(day, spy)}

        def chart(sym, interval="1m", rng="5d", prepost=False):
            return {}, bars[sym]

        with tempfile.TemporaryDirectory() as tmp:
            os.environ["BUYS_FEED_PATH"] = os.path.join(tmp, "buys.json")
            os.environ["DT_SHADOW"] = os.path.join(tmp, "shadow.json")
            ledger = {
                "account": {
                    "name": "paper", "startingEquity": 1000.0, "openedOn": "2026-11-30",
                    "currency": "USD", "createdAt": "2026-12-04T08:00:00-05:00",
                },
                "balances": {
                    "cash": 1000.0, "equity": 1000.0, "openNotional": 0, "buyingPower": 4000.0,
                    "versusStartUsd": 0.0, "versusStartPct": 0.0,
                    "asOf": "2026-12-04T08:00:00-05:00", "asOfEt": "2026-12-04 8:00 AM ET",
                },
                "openPositions": [], "closedTrades": [], "events": [], "dailyLog": [],
                "sizing": dict(SIZING),
            }
            watch = {
                "date": "2026-12-04", "phase": "open", "spy": {"priorTrendUp": True}, "screenedOut": [],
                "names": [
                    {"symbol": "AAA", "gapPct": 4.0, "rvol": 3.0, "prevClose": 96.0, "rule201PrevDay": False},
                    {"symbol": "BBB", "gapPct": 4.0, "rvol": 3.0, "prevClose": 48.0, "rule201PrevDay": False},
                ],
            }
            previous = (D.LEDGER, D.WATCHLIST, D.BOOK, D.PUBLIC_BOOK, D.chart, shadow.SHADOW, E.BASE)
            D.LEDGER = os.path.join(tmp, "ledger.json")
            D.WATCHLIST = os.path.join(tmp, "watchlist.json")
            D.BOOK = tmp
            D.PUBLIC_BOOK = os.path.join(tmp, "book.json")
            D.chart = with_daily(chart)
            shadow.SHADOW = os.environ["DT_SHADOW"]
            E.BASE = tmp
            D.save_json(D.LEDGER, ledger)
            D.save_json(D.WATCHLIST, watch)
            with open(os.path.join(tmp, "rules.md"), "w", encoding="utf-8") as handle:
                handle.write("# Paper day-trade book — draft rules (v1.1)\n\nPaper only.\n")
            try:
                snaps = []
                for slot in ("2026-12-04T16:10:00-05:00", "2026-12-04T16:20:00-05:00", "2026-12-04T16:35:00-05:00"):
                    os.environ["DT_NOW"] = slot
                    review.main()
                    self.assertEqual(E.main(os.path.join(tmp, "book.json")), 0)
                    snap = {}
                    for name in ("ledger.json", "ledger.md", "shadow.json", "buys.json", "book.json"):
                        with open(os.path.join(tmp, name), "rb") as handle:
                            snap[name] = handle.read()
                    with open(os.path.join(tmp, "reviews", "2026-12-04.md"), "rb") as handle:
                        snap["review"] = handle.read()
                    snaps.append(snap)
                self.assertEqual(snaps[1], snaps[0])
                self.assertEqual(snaps[2], snaps[0])
                saved = D.load_json(D.LEDGER)
                self.assertEqual(len([event for event in saved["events"] if event["type"] == "eod_review"]), 1)
                self.assertEqual([row["date"] for row in saved["dailyLog"]], ["2026-12-04"])
                self.assertEqual(len(saved["closedTrades"]), 1)
                self.assertEqual(saved["openPositions"], [])
                self.assertEqual(saved["balances"]["asOf"], "2026-12-04T16:10:00-05:00")
                shadow_doc = json.loads(snaps[0]["shadow.json"])
                self.assertEqual(len(shadow_doc["signals"]), len({(row["date"], row["symbol"], row["side"], row["variant"]) for row in shadow_doc["signals"]}))
                self.assertTrue(all(row["date"] == "2026-12-04" for row in shadow_doc["signals"]))
                feed = json.loads(snaps[0]["buys.json"])
                self.assertEqual(len(feed["recent"]), 1)
                self.assertEqual(feed["recent"][0]["symbol"], "BBB")
                self.assertIn(b"Process score:", snaps[0]["review"])
            finally:
                D.LEDGER, D.WATCHLIST, D.BOOK, D.PUBLIC_BOOK, D.chart, shadow.SHADOW, E.BASE = previous
                os.environ.pop("BUYS_FEED_PATH", None)
                os.environ.pop("DT_SHADOW", None)
                os.environ.pop("DT_NOW", None)


class IntradayHaltTest(unittest.TestCase):
    def _bars(self):
        day = datetime.date(2026, 12, 4)
        aaa, ccc, spy = [], [], []
        for offset in range(31):
            hour, minute = divmod(9 * 60 + 30 + offset, 60)
            if offset == 2:
                aaa.append(minute_bar(day, hour, minute, 97.5, 97.8, 97.2, 97.4))
            else:
                aaa.append(minute_bar(day, hour, minute, 100.2, 100.4, 100.0, 100.2))
            if offset < 5:
                ccc.append(minute_bar(day, hour, minute, 50.05, 50.60, 49.40, 50.10))
            elif offset == 5:
                ccc.append(minute_bar(day, hour, minute, 50.55, 51.10, 50.50, 50.90))
            else:
                ccc.append(minute_bar(day, hour, minute, 50.90, 51.20, 50.70, 51.00))
            base = 500 + offset * 0.20
            spy.append(minute_bar(day, hour, minute, base, base + 0.10, base - 0.02, base + 0.08))
        return {"AAA": aaa, "CCC": ccc, "SPY": spy}

    def _paths(self, tmp, chart, ledger, watch):
        os.environ["BUYS_FEED_PATH"] = os.path.join(tmp, "buys.json")
        with open(os.environ["BUYS_FEED_PATH"], "w", encoding="utf-8") as handle:
            handle.write('{"latestId":"seed","latest":{},"recent":[]}\n')
        D.LEDGER = os.path.join(tmp, "ledger.json")
        D.WATCHLIST = os.path.join(tmp, "watchlist.json")
        D.BOOK = tmp
        D.chart = with_daily(chart)
        D.save_json(D.LEDGER, ledger)
        D.save_json(D.WATCHLIST, watch)

    def test_halt_and_a_taken_name_do_not_open_another_trade(self):
        bars = self._bars()

        def chart(sym, interval="1m", rng="5d", prepost=False):
            return {}, bars[sym]

        watch = {
            "date": "2026-12-04", "phase": "open", "spy": {"priorTrendUp": True},
            "names": [{"symbol": "CCC", "gapPct": 4.0, "rvol": 3.0, "prevClose": 48.0, "rule201PrevDay": False}],
        }
        account = {
            "startingEquity": 1000.0, "openedOn": "2026-11-30", "currency": "USD",
            "createdAt": "2026-12-04T08:00:00-05:00",
        }
        balances = {
            "cash": 1000.0, "equity": 1000.0, "openNotional": 0, "buyingPower": 4000.0,
            "versusStartUsd": 0.0, "versusStartPct": 0.0,
            "asOf": "2026-12-04T08:00:00-05:00", "asOfEt": "2026-12-04 8:00 AM ET",
        }
        previous = (D.LEDGER, D.WATCHLIST, D.BOOK, D.chart)
        try:
            with tempfile.TemporaryDirectory() as tmp:
                self._paths(tmp, chart, {
                    "account": account, "balances": dict(balances),
                    "day": {
                        "date": "2026-12-04", "startEquity": 1000.0, "realizedPnl": 0.0, "trades": 0,
                        "wins": 0, "losses": 0, "halted": False, "haltReason": None, "lastProcessedTs": None,
                        "lastProcessedBarEt": None, "tradedSymbols": [], "maxConcurrent": 0, "blocked": [],
                    },
                    "openPositions": [], "closedTrades": [], "events": [], "dailyLog": [],
                    "sizing": dict(SIZING),
                }, watch)
                events = step_mod.step(at("2026-12-04T10:15:00-05:00"))
                self.assertTrue(events)
                self.assertEqual(events[0]["type"], "entry")
                self.assertEqual(events[0]["symbol"], "CCC")
            with tempfile.TemporaryDirectory() as tmp:
                opened = minute_bar(datetime.date(2026, 12, 4), 9, 30, 100.2, 100.4, 100.0, 100.2)
                self._paths(tmp, chart, {
                    "account": account, "balances": dict(balances),
                    "day": {
                        "date": "2026-12-04", "startEquity": 1000.0, "realizedPnl": 0.0, "trades": 1,
                        "wins": 0, "losses": 0, "halted": False, "haltReason": None, "lastProcessedTs": None,
                        "lastProcessedBarEt": None, "tradedSymbols": ["AAA"], "maxConcurrent": 1, "blocked": [],
                    },
                    "openPositions": [{
                        "id": "dt-2026-12-04-AAA-1", "symbol": "AAA", "side": "long", "setup": "ORB", "qty": 20,
                        "trigger": 100.2, "entry": 100.0, "stop": 98.0, "plannedStop": 98.0, "target": 104.0,
                        "initialRiskPerShare": 2.0, "riskUsd": 40.0, "plannedRiskUsd": 20.0, "notional": 2000.0,
                        "entryTs": opened["t"], "openedAt": "2026-12-04T09:30:00-05:00",
                        "openedEt": "2026-12-04 9:30 AM ET", "beMoved": False, "planned": True,
                    }],
                    "closedTrades": [], "events": [], "dailyLog": [],
                }, watch)
                with open(os.environ["BUYS_FEED_PATH"], "rb") as handle:
                    seed = handle.read()
                events = step_mod.step(at("2026-12-04T10:15:00-05:00"))
                self.assertEqual([event["type"] for event in events], ["exit", "halt"])
                saved = D.load_json(D.LEDGER)
                self.assertTrue(saved["day"]["halted"])
                self.assertEqual(saved["day"]["tradedSymbols"], ["AAA"])
                self.assertEqual(saved["openPositions"], [])
                self.assertFalse(any(event["type"] == "entry" for event in saved["events"]))
                self.assertLessEqual(saved["day"]["realizedPnl"], -40)
                with open(os.environ["BUYS_FEED_PATH"], "rb") as handle:
                    self.assertEqual(handle.read(), seed)
                again = step_mod.step(at("2026-12-04T10:40:00-05:00"))
                self.assertEqual(again, [])
                saved = D.load_json(D.LEDGER)
                saved["day"]["lastProcessedTs"] = None
                D.save_json(D.LEDGER, saved)
                rewound = step_mod.step(at("2026-12-04T10:45:00-05:00"))
                self.assertFalse(any(event["type"] == "entry" for event in rewound))
                saved = D.load_json(D.LEDGER)
                self.assertEqual([event["type"] for event in saved["events"]], ["exit", "halt"])
                self.assertEqual(saved["day"]["tradedSymbols"], ["AAA"])
                self.assertEqual(len(saved["closedTrades"]), 1)
                with open(os.environ["BUYS_FEED_PATH"], "rb") as handle:
                    self.assertEqual(handle.read(), seed)
        finally:
            D.LEDGER, D.WATCHLIST, D.BOOK, D.chart = previous
            os.environ.pop("BUYS_FEED_PATH", None)


class DayTradeWorkflowTest(unittest.TestCase):
    def test_marker_push_runs_the_scheduled_path(self):
        with open(DAY_TRADE_WORKFLOW, encoding="utf-8") as handle:
            text = handle.read()
        crons = [line.strip() for line in text.splitlines() if "cron:" in line]
        self.assertEqual(
            crons,
            [
                "- cron: '29 20 * * 1-5'",
                "- cron: '29 21 * * 1-5'",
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
            "git add stocks/day-trade/book.json stocks/day-trade/engine stocks/buys.json stocks/config-drift.json stocks/config-drift.md",
            text,
        )
        self.assertIn(
            "git add stocks/day-trade/book.json stocks/day-trade/engine/ledger.json stocks/day-trade/engine/ledger.md stocks/config-drift.json stocks/config-drift.md",
            text,
        )
        self.assertIn("stocktwits_snapshot.py || true", text)
        self.assertIn("git add stocks/day-trade/stocktwits", text)
        self.assertIn("git add stocks/day-trade/shadow.json", text)
        self.assertIn("[ -f stocks/day-trade/shadow.json ]", text)
        self.assertIn("premarket_plan.py --archive-written", text)
        self.assertIn("git add paper-trading/watchlists", text)
        self.assertIn("git add paper-trading/logs", text)
        self.assertIn("paper-trading/watchlists/YYYY-MM-DD.json", text)
        self.assertNotIn("archive-watchlist.yml", text)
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


class MorningWatchlistArchiveTest(unittest.TestCase):
    def test_preopen_archive_is_append_only_and_skips_later_phases(self):
        import inspect
        self.assertIn("archive_morning_watchlist(wl)", inspect.getsource(plan.build))
        with tempfile.TemporaryDirectory() as tmp:
            morning = {"date": "2026-12-09", "phase": "pre-open", "names": [{"symbol": "AAA"}], "screenedOut": []}
            first = plan.archive_morning_watchlist(morning, tmp)
            self.assertTrue(first.endswith("2026-12-09.json"))
            with open(first, encoding="utf-8") as handle:
                self.assertEqual(json.load(handle)["names"][0]["symbol"], "AAA")
            later = {"date": "2026-12-09", "phase": "pre-open", "names": [{"symbol": "BBB"}], "screenedOut": []}
            self.assertEqual(plan.archive_morning_watchlist(later, tmp), first)
            with open(first, encoding="utf-8") as handle:
                self.assertEqual(json.load(handle)["names"][0]["symbol"], "AAA")
            post = {"date": "2026-12-09", "phase": "post-OR", "names": [{"symbol": "CCC"}]}
            self.assertIsNone(plan.archive_morning_watchlist(post, tmp))
            self.assertFalse(os.path.exists(os.path.join(tmp, "2026-12-12.json")))
            self.assertIsNone(plan.archive_morning_watchlist(
                {"date": "2026-12-12", "phase": "post-OR", "names": [{"symbol": "CCC"}]}, tmp,
            ))
            self.assertFalse(os.path.exists(os.path.join(tmp, "2026-12-12.json")))
            other = plan.archive_morning_watchlist(
                {"date": "2026-12-10", "phase": "pre-open", "names": [{"symbol": "DDD"}]}, tmp,
            )
            self.assertTrue(os.path.exists(first))
            self.assertTrue(other.endswith("2026-12-10.json"))
            filtered = plan.archive_morning_watchlist({
                "date": "2026-12-11",
                "phase": "pre-open",
                "names": [{"symbol": "AAA"}, {"symbol": "Cody"}],
                "screenedOut": [],
            }, tmp)
            with open(filtered, encoding="utf-8") as handle:
                text = handle.read()
            self.assertIsNone(D.public_blocked(text))
            self.assertEqual([row["symbol"] for row in json.loads(text)["names"]], ["AAA"])
            self.assertIsNone(plan.archive_morning_watchlist(
                {"date": "2026-12-13", "phase": "pre-open", "names": [], "note": "Cody"}, tmp,
            ))
            self.assertFalse(os.path.exists(os.path.join(tmp, "2026-12-13.json")))

    def test_archive_written_does_not_rebuild_the_watchlist(self):
        with tempfile.TemporaryDirectory() as tmp:
            previous = (D.WATCHLIST, plan.WATCH_ARCHIVE, sys.argv)
            D.WATCHLIST = os.path.join(tmp, "watchlist.json")
            plan.WATCH_ARCHIVE = os.path.join(tmp, "archive")
            D.save_json(D.WATCHLIST, {
                "date": "2026-12-09", "phase": "pre-open", "names": [{"symbol": "AAA"}],
            })

            def explode(*_args, **_kwargs):
                raise AssertionError("archive must not rebuild the watchlist")

            old_build = plan.build
            plan.build = explode
            sys.argv = ["premarket_plan.py", "--archive-written"]
            try:
                plan.main()
                path = os.path.join(plan.WATCH_ARCHIVE, "2026-12-09.json")
                self.assertTrue(os.path.exists(path))
                D.save_json(D.WATCHLIST, {
                    "date": "2026-12-09", "phase": "pre-open", "names": [{"symbol": "BBB"}],
                })
                plan.main()
                with open(path, encoding="utf-8") as handle:
                    self.assertEqual(json.load(handle)["names"][0]["symbol"], "AAA")
                D.save_json(D.WATCHLIST, {
                    "date": "2026-12-09", "phase": "post-OR", "names": [{"symbol": "CCC"}],
                })
                plan.main()
                with open(path, encoding="utf-8") as handle:
                    self.assertEqual(json.load(handle)["names"][0]["symbol"], "AAA")
            finally:
                plan.build = old_build
                D.WATCHLIST, plan.WATCH_ARCHIVE, sys.argv = previous


def minute_series(day, build):
    bars = []
    for offset in range(40):
        hour, minute = divmod(9 * 60 + 30 + offset, 60)
        bars.append(build(day, hour, minute, offset))
    return bars


def breakout_minutes(day):
    def build(_day, hour, minute, offset):
        if offset < 5:
            return minute_bar(_day, hour, minute, 100.10, 101.20, 99.00, 100.20)
        if offset == 5:
            return minute_bar(_day, hour, minute, 101.10, 101.70, 101.05, 101.40)
        return minute_bar(_day, hour, minute, 101.40, 101.80, 101.20, 101.50)
    return minute_series(day, build)


def rising_spy(day):
    def build(_day, hour, minute, offset):
        base = 500 + offset * 0.15
        return minute_bar(_day, hour, minute, base, base + 0.10, base - 0.05, base + 0.08)
    return minute_series(day, build)


def dip_minutes(day):
    def build(_day, hour, minute, offset):
        if offset == 2:
            return minute_bar(_day, hour, minute, 100.2, 100.3, 97.2, 97.4)
        return minute_bar(_day, hour, minute, 100.2, 100.4, 100.0, 100.2)
    return minute_series(day, build)


class EntryGateTests(unittest.TestCase):
    def _book(self, tmp, chart, ledger, watch):
        os.environ["BUYS_FEED_PATH"] = os.path.join(tmp, "buys.json")
        D.LEDGER = os.path.join(tmp, "ledger.json")
        D.WATCHLIST = os.path.join(tmp, "watchlist.json")
        D.BOOK = tmp
        D.chart = with_daily(chart)
        D.save_json(D.LEDGER, ledger)
        D.save_json(D.WATCHLIST, watch)

    def _ledger(self, equity=1000.0, paused=False, since="2026-12-04", trades=None, positions=None):
        ledger = {
            "account": {
                "startingEquity": 1000.0, "openedOn": "2026-11-30", "currency": "USD",
                "createdAt": "2026-12-04T08:00:00-05:00",
            },
            "balances": {
                "cash": equity, "equity": equity, "openNotional": 0, "buyingPower": equity,
                "versusStartUsd": round(equity - 1000, 2), "versusStartPct": round((equity - 1000) / 10, 2),
                "asOf": "2026-12-04T08:00:00-05:00", "asOfEt": "2026-12-04 8:00 AM ET",
            },
            "openPositions": positions or [],
            "closedTrades": trades or [],
            "events": [],
            "dailyLog": [],
            "sizing": dict(SIZING),
        }
        if paused:
            ledger["entriesPaused"] = {
                "entries_paused": True,
                "since": since,
                "reason": "paused for the test",
            }
        return ledger

    def _watch(self, symbol="AAA"):
        return {
            "date": "2026-12-04", "phase": "open", "spy": {"priorTrendUp": True},
            "names": [{"symbol": symbol, "gapPct": 4.0, "rvol": 3.0, "prevClose": 96.0, "rule201PrevDay": False}],
            "screenedOut": [{"symbol": "GAP", "gapPct": 1.0, "rvol": 1.1, "prevClose": 99.0, "rule201PrevDay": False}],
        }

    def _run(self, ledger, bars, watch=None):
        day = datetime.date(2026, 12, 4)
        names = {}
        for symbol, series in bars.items():
            names[symbol] = series

        def chart(sym, interval="1m", rng="5d", prepost=False):
            return {}, names[sym]

        with tempfile.TemporaryDirectory() as tmp:
            previous = (D.LEDGER, D.WATCHLIST, D.BOOK, D.chart)
            self._book(tmp, chart, ledger, watch or self._watch())
            try:
                events = step_mod.step(at("2026-12-04T10:15:00-05:00"))
                saved = D.load_json(D.LEDGER)
                shadow_path = os.path.join(tmp, "shadow.json")
                document = shadow.record_session(
                    "2026-12-04",
                    {"AAA": breakout_minutes(day), "SPY": rising_spy(day), "GAP": session_orb()},
                    path=shadow_path,
                )
                return events, saved, document
            finally:
                D.LEDGER, D.WATCHLIST, D.BOOK, D.chart = previous
                os.environ.pop("BUYS_FEED_PATH", None)

    def test_pause_blocks_entries_and_shadow_still_records(self):
        day = datetime.date(2026, 12, 4)
        bars = {"AAA": breakout_minutes(day), "SPY": rising_spy(day)}
        open_events, _, _ = self._run(self._ledger(paused=False), bars)
        self.assertEqual([event["type"] for event in open_events], ["entry"])
        events, saved, document = self._run(
            self._ledger(paused=True, since="2026-12-04"), bars,
        )
        self.assertFalse(any(event["type"] == "entry" for event in events))
        self.assertEqual(saved["openPositions"], [])
        self.assertTrue(any("entries paused" in row["reason"] for row in saved["day"]["blocked"]))
        self.assertTrue(document["signals"])
        self.assertTrue(any(row["variant"] == "gap_rvol" for row in document["signals"]))
        self.assertTrue(saved["entriesPaused"]["entries_paused"])

    def test_pause_still_closes_an_open_position(self):
        day = datetime.date(2026, 12, 4)
        opened = datetime.datetime(2026, 12, 4, 9, 30, tzinfo=ET)
        position = {
            "id": "dt-2026-12-04-AAA-1", "symbol": "AAA", "side": "long", "setup": "ORB", "qty": 1,
            "trigger": 100.2, "entry": 100.0, "stop": 98.0, "plannedStop": 98.0, "target": 104.0,
            "initialRiskPerShare": 2.0, "riskUsd": 2.0, "plannedRiskUsd": 20.0, "notional": 100.0,
            "entryTs": int(opened.timestamp()), "openedAt": "2026-12-04T09:30:00-05:00",
            "openedEt": "2026-12-04 9:30 AM ET", "beMoved": False, "planned": True,
        }
        bars = {"AAA": dip_minutes(day), "CCC": breakout_minutes(day), "SPY": rising_spy(day)}
        events, saved, _document = self._run(
            self._ledger(paused=True, since="2026-12-04", positions=[position]),
            bars,
            self._watch("CCC"),
        )
        self.assertEqual([event["type"] for event in events if event["type"] == "exit"], ["exit"])
        self.assertEqual(events[0]["symbol"], "AAA")
        self.assertFalse(any(event["type"] == "entry" for event in events))
        self.assertEqual(saved["openPositions"], [])
        self.assertEqual(saved["closedTrades"][0]["symbol"], "AAA")
        self.assertEqual(saved["closedTrades"][0]["exitReason"], "stop")

    def test_pause_starts_on_its_since_date(self):
        day = datetime.date(2026, 12, 4)
        bars = {"AAA": breakout_minutes(day), "SPY": rising_spy(day)}
        events, saved, _document = self._run(
            self._ledger(paused=True, since="2026-12-11"), bars,
        )
        self.assertEqual([event["type"] for event in events], ["entry"])
        self.assertEqual(len(saved["openPositions"]), 1)
        paused, why = D.entries_paused(saved, datetime.date(2026, 12, 11))
        self.assertTrue(paused)
        self.assertIn("2026-12-11", why)

    def test_drawdown_blocks_without_the_pause_flag_and_peak_holds(self):
        ledger = {
            "account": {"startingEquity": 1000.0, "openedOn": "2026-11-30"},
            "balances": {"equity": 1000.0, "cash": 1000.0},
            "closedTrades": [],
            "dailyLog": [{"date": "2026-12-07", "equityStart": 955.27, "equityEnd": 1010.14}],
        }
        D.note_equity(ledger, 926.56, "2026-12-10T16:00:00-05:00")
        self.assertEqual(ledger["riskState"]["peakEquity"], 1010.14)
        self.assertEqual(ledger["riskState"]["peakEquityAsOf"], "2026-12-07")
        self.assertFalse(ledger["riskState"]["drawdownBlocked"])
        D.note_equity(ledger, 1100, "2026-12-11T10:00:00-05:00")
        self.assertEqual(ledger["riskState"]["peakEquity"], 1100.0)
        self.assertEqual(ledger["riskState"]["peakEquityAsOf"], "2026-12-11T10:00:00-05:00")
        D.note_equity(ledger, 1000, "2026-12-11T16:00:00-05:00")
        self.assertEqual(ledger["riskState"]["peakEquity"], 1100.0)
        self.assertEqual(ledger["riskState"]["peakEquityAsOf"], "2026-12-11T10:00:00-05:00")
        self.assertIsNone(D.drawdown_reason(1100, 990.01))
        self.assertIn("drawdown block", D.drawdown_reason(1100, 990))
        self.assertIn("10.00%", D.drawdown_reason(1000, 900))
        self.assertIsNone(D.drawdown_reason(1000, 900.01))
        both = self._ledger(equity=800, paused=True, since="2026-12-04")
        reason = D.entry_block_reason(both, datetime.date(2026, 12, 4), 800)
        self.assertIn("entries paused", reason)
        self.assertIn("drawdown block", reason)
        only_drawdown = self._ledger(equity=800, paused=False)
        drawdown = D.entry_block_reason(only_drawdown, datetime.date(2026, 12, 4), 800)
        self.assertNotIn("entries paused", drawdown)
        self.assertIn("drawdown block", drawdown)
        only_pause = self._ledger(equity=1000, paused=True, since="2026-12-04")
        pause = D.entry_block_reason(only_pause, datetime.date(2026, 12, 4), 1000)
        self.assertIn("entries paused", pause)
        self.assertNotIn("drawdown block", pause)

        day = datetime.date(2026, 12, 4)
        bars = {"AAA": breakout_minutes(day), "SPY": rising_spy(day)}
        events, saved, _document = self._run(self._ledger(equity=800, paused=False), bars)
        self.assertFalse(any(event["type"] == "entry" for event in events))
        self.assertEqual(saved["openPositions"], [])
        self.assertTrue(any("drawdown block" in row["reason"] for row in saved["day"]["blocked"]))
        self.assertGreaterEqual(saved["riskState"]["peakEquity"], 1000)
        self.assertFalse(saved.get("entriesPaused", {}).get("entries_paused") is True)

    def test_mean_r_flag_does_not_block_entries(self):
        self.assertEqual(D.LIVE_MEAN_R_CI_LOW, -0.062)
        self.assertIn("v1.1", D.LIVE_MEAN_R_CI_SOURCE)
        self.assertIn("640", D.LIVE_MEAN_R_CI_SOURCE)
        low = D.live_mean_r({"closedTrades": [{"r": -0.4}] * 11})
        self.assertEqual(low["meanR"], -0.4)
        self.assertEqual(low["trades"], 11)
        self.assertTrue(low["belowBound"])
        self.assertFalse(low["blocksEntries"])
        self.assertTrue(low["belowMinSample"])
        self.assertEqual(low["minSample"], 30)
        self.assertIn("30", low["note"])
        self.assertIn("does not block", low["note"])
        self.assertFalse(D.live_mean_r({"closedTrades": [{"r": -0.062}]})["belowBound"])
        self.assertTrue(D.live_mean_r({"closedTrades": [{"r": -0.063}]})["belowBound"])
        wide = D.live_mean_r({"closedTrades": [{"r": -0.1}] * 30})
        self.assertTrue(wide["belowBound"])
        self.assertFalse(wide["belowMinSample"])
        self.assertFalse(wide["blocksEntries"])
        self.assertNotIn("under the", wide["note"])

        day = datetime.date(2026, 12, 4)
        bars = {"AAA": breakout_minutes(day), "SPY": rising_spy(day)}
        trades = [{
            "date": "2026-12-01", "symbol": "ZZZ", "side": "long", "setup": "ORB", "qty": 1,
            "entry": 10.0, "exit": 9.0, "exitReason": "stop", "pnl": -1.0, "r": -1.0,
        }]
        events, saved, _document = self._run(self._ledger(paused=False, trades=trades), bars)
        self.assertEqual([event["type"] for event in events], ["entry"])
        self.assertTrue(saved["riskState"]["liveMeanR"]["belowBound"])
        self.assertFalse(saved["riskState"]["liveMeanR"]["blocksEntries"])
        self.assertEqual(saved["riskState"]["liveMeanR"]["ciLow"], -0.062)

    def test_published_book_is_paused_on_v1_3(self):
        rules_path = os.path.join(ROOT, "stocks", "day-trade", "engine", "rules.md")
        ledger_path = os.path.join(ROOT, "stocks", "day-trade", "engine", "ledger.json")
        book_path = os.path.join(ROOT, "stocks", "day-trade", "book.json")
        with open(rules_path, encoding="utf-8") as handle:
            rules = handle.read()
        rules_lines = rules.splitlines()
        self.assertIn("v1.3", rules_lines[0])
        self.assertNotIn("No backtest has been run", rules_lines[2])
        self.assertIn("+0.039R", rules_lines[2])
        self.assertIn("-0.062", rules_lines[2])
        self.assertIn("+0.142", rules_lines[2])
        self.assertIn("0.10%", rules_lines[2])
        self.assertIn("every pre-registered variant failed", rules_lines[2])
        self.assertIn("at least 150 trades", rules)
        self.assertIn("+0.2R", rules)
        self.assertIn("independent strategy tester", rules)
        self.assertIn("entries_paused", rules)
        with open(ledger_path, encoding="utf-8") as handle:
            ledger = json.load(handle)
        self.assertTrue(ledger["entriesPaused"]["entries_paused"])
        self.assertEqual(ledger["entriesPaused"]["since"], "2026-12-11")
        self.assertIn("independent strategy tester", ledger["entriesPaused"]["reason"])
        gate = D.public_entry_gate(json.loads(json.dumps(ledger)))
        self.assertTrue(gate["entriesPaused"])
        self.assertEqual(gate["pauseSince"], "2026-12-11")
        self.assertEqual(gate["peakEquity"], 1010.14)
        self.assertFalse(gate["drawdownBlocked"])
        self.assertEqual(gate["liveMeanR"]["trades"], 11)
        self.assertEqual(gate["liveMeanR"]["meanR"], -0.3991)
        self.assertTrue(gate["liveMeanR"]["belowBound"])
        self.assertFalse(gate["liveMeanR"]["blocksEntries"])
        self.assertTrue(gate["liveMeanR"]["belowMinSample"])
        with open(book_path, encoding="utf-8") as handle:
            book = json.load(handle)
        self.assertEqual(book["rulesVersion"], "1.3")
        self.assertTrue(book["entryGate"]["entriesPaused"])
        self.assertEqual(book["entryGate"]["liveMeanR"]["ciLow"], -0.062)
        self.assertTrue(book["entryGate"]["liveMeanR"]["belowBound"])
        self.assertFalse(book["entryGate"]["liveMeanR"]["blocksEntries"])
        self.assertIn("no claim these setups make money", book["disclaimer"])
        self.assertIsNone(D.public_blocked(json.dumps(book)))
        self.assertIsNone(D.public_blocked(rules))



class FetchGapReplayTest(unittest.TestCase):
    """A stop inside a one-symbol fetch gap is filled when the bars return."""

    def _bars(self, day):
        aaa, zzz, spy = [], [], []
        for offset in range(121):
            hour, minute = divmod(9 * 60 + 30 + offset, 60)
            if hour == 10 and minute == 22:
                aaa.append(minute_bar(day, hour, minute, 99.5, 99.6, 98.7, 99.0))
            else:
                aaa.append(minute_bar(day, hour, minute, 100.2, 100.4, 100.0, 100.2))
            if offset == 0:
                zzz.append(minute_bar(day, hour, minute, 50.0, 51.6, 49.9, 50.2))
            elif offset < 5:
                zzz.append(minute_bar(day, hour, minute, 50.2, 50.4, 50.0, 50.3))
            else:
                price = 51.0 + offset * 0.01
                zzz.append(minute_bar(day, hour, minute, price, price + 0.05, price - 0.02, price + 0.03))
            base = 500 + offset * 0.02
            spy.append(minute_bar(day, hour, minute, base, base + 0.05, base - 0.02, base + 0.03))
        return {"AAA": aaa, "ZZZ": zzz, "SPY": spy}

    def _run(self, tmp, bars, fail_at):
        os.environ["BUYS_FEED_PATH"] = os.path.join(tmp, "buys.json")
        os.environ["DT_SHADOW"] = os.path.join(tmp, "shadow.json")
        fail = {"symbols": set(), "when": None}
        secret = "SHOULD-NOT-LEAK"

        def chart(sym, interval="1m", rng="5d", prepost=False):
            if sym in fail["symbols"]:
                if sym == "AAA":
                    raise D.DataError("Authorization: Bearer " + secret)
                raise D.DataError("no chart for " + sym)
            return {}, bars[sym]

        day = datetime.date(2026, 12, 4)
        opened = minute_bar(day, 9, 40, 100.2, 100.4, 100.0, 100.2)
        ledger = {
            "account": {
                "startingEquity": 1000.0, "openedOn": "2026-11-30", "currency": "USD",
                "createdAt": "2026-12-04T08:00:00-05:00",
            },
            "balances": {
                "cash": 1000.0, "equity": 1000.0, "openNotional": 1000.0, "buyingPower": 4000.0,
                "versusStartUsd": 0.0, "versusStartPct": 0.0,
                "asOf": "2026-12-04T08:00:00-05:00", "asOfEt": "2026-12-04 8:00 AM ET",
            },
            "day": {
                "date": "2026-12-04", "startEquity": 1000.0, "realizedPnl": 0.0, "trades": 1,
                "wins": 0, "losses": 0, "halted": False, "haltReason": None, "lastProcessedTs": None,
                "lastProcessedBarEt": None, "tradedSymbols": ["AAA"], "maxConcurrent": 1, "blocked": [],
            },
            "openPositions": [{
                "id": "dt-2026-12-04-AAA-1", "symbol": "AAA", "side": "long", "setup": "ORB", "qty": 10,
                "trigger": 100.0, "entry": 100.0, "stop": 99.0, "plannedStop": 99.0, "target": 102.0,
                "initialRiskPerShare": 1.0, "riskUsd": 10.0, "plannedRiskUsd": 10.0, "notional": 1000.0,
                "entryTs": opened["t"], "openedAt": "2026-12-04T09:40:00-05:00",
                "openedEt": "2026-12-04 9:40 AM ET", "beMoved": False, "planned": True,
            }],
            "closedTrades": [], "events": [], "dailyLog": [],
        }
        watch = {
            "date": "2026-12-04", "phase": "open", "spy": {"priorTrendUp": True},
            "names": [
                {"symbol": "AAA", "gapPct": 4.0, "rvol": 3.0, "prevClose": 96.0, "rule201PrevDay": False},
                {"symbol": "ZZZ", "gapPct": 4.0, "rvol": 3.0, "prevClose": 48.0, "rule201PrevDay": False},
            ],
        }
        D.LEDGER = os.path.join(tmp, "ledger.json")
        D.WATCHLIST = os.path.join(tmp, "watchlist.json")
        D.BOOK = tmp
        D.chart = with_daily(chart)
        shadow.SHADOW = os.environ["DT_SHADOW"]
        D.save_json(D.LEDGER, ledger)
        D.save_json(D.WATCHLIST, watch)
        out = io.StringIO()
        with redirect_stdout(out):
            step_mod.step(at("2026-12-04T10:15:00-05:00"))
        after_open = D.load_json(D.LEDGER)
        self.assertEqual(len(after_open["openPositions"]), 1)
        self.assertEqual(after_open["closedTrades"], [])
        held_ts = after_open["day"]["lastProcessedTs"]
        stop_bar = next(bar for bar in bars["AAA"] if bar["dt"].hour == 10 and bar["dt"].minute == 22)
        self.assertLess(held_ts, stop_bar["t"])
        if fail_at:
            fail["symbols"] = set(fail_at)
            with redirect_stdout(out):
                step_mod.step(at("2026-12-04T10:45:00-05:00"))
                step_mod.step(at("2026-12-04T10:45:00-05:00"))
            during = D.load_json(D.LEDGER)
            self.assertEqual(during["day"]["lastProcessedTs"], held_ts)
            self.assertEqual(during["openPositions"][0]["symbol"], "AAA")
            self.assertEqual(during["closedTrades"], [])
            notes = during["dailyLog"][0]["dataNotes"]
            aaa = [note for note in notes if note.get("symbol") == "AAA"]
            zzz = [note for note in notes if note.get("symbol") == "ZZZ"]
            self.assertEqual(len(aaa), 1)
            self.assertEqual(aaa[0]["kind"], "symbol_bar_fetch_failed")
            self.assertTrue(aaa[0]["openPosition"])
            self.assertEqual(during["dailyLog"][0]["trades"], 1)
            self.assertEqual(len(zzz), 1)
            self.assertFalse(zzz[0]["openPosition"])
            window_start = datetime.datetime.fromisoformat(aaa[0]["windowStart"]).timestamp()
            window_end = datetime.datetime.fromisoformat(aaa[0]["windowEnd"]).timestamp()
            self.assertLessEqual(window_start, stop_bar["t"])
            self.assertGreaterEqual(window_end, stop_bar["t"])
            self.assertNotIn(secret, out.getvalue())
            self.assertNotIn(secret, json.dumps(during))
            self.assertIn("HOLD AAA", out.getvalue())
            fail["symbols"] = set()
        with redirect_stdout(out):
            step_mod.step(at("2026-12-04T11:00:00-05:00"))
            step_mod.step(at("2026-12-04T11:00:00-05:00"))
        saved = D.load_json(D.LEDGER)
        self.assertEqual(len(saved["closedTrades"]), 1)
        closed = saved["closedTrades"][0]
        self.assertEqual(closed["exitReason"], "stop")
        self.assertEqual(closed["exitAt"], stop_bar["dt"].isoformat(timespec="seconds"))
        self.assertEqual(closed["exit"], round(99.0 * (1 - D.R["slippage"]), 4))
        self.assertEqual(saved["openPositions"], [])
        self.assertEqual([event["type"] for event in saved["events"] if event["type"] == "exit"], ["exit"])
        self.assertFalse(any(event["type"] == "entry" for event in saved["events"]))
        self.assertEqual(saved["day"]["tradedSymbols"], ["AAA"])
        if fail_at:
            fail["symbols"] = {"ZZZ"}
            cursor = saved["day"]["lastProcessedTs"]
            with redirect_stdout(out):
                step_mod.step(at("2026-12-04T11:20:00-05:00"))
            saved = D.load_json(D.LEDGER)
            self.assertGreater(saved["day"]["lastProcessedTs"], cursor)
            flat = [note for note in saved["dailyLog"][0]["dataNotes"] if note.get("symbol") == "ZZZ"]
            self.assertTrue(flat)
            self.assertFalse(flat[-1]["openPosition"])
            self.assertEqual(len(saved["closedTrades"]), 1)
            fail["symbols"] = set()
            os.environ["DT_NOW"] = "2026-12-04T16:10:00-05:00"
            with redirect_stdout(out):
                review.main()
            saved = D.load_json(D.LEDGER)
            kept = [note for note in saved["dailyLog"][0]["dataNotes"] if note.get("kind") == "symbol_bar_fetch_failed"]
            symbols = {note["symbol"] for note in kept}
            self.assertIn("AAA", symbols)
            self.assertTrue(any(note["symbol"] == "AAA" and note["openPosition"] for note in kept))
        self.assertNotIn(secret, out.getvalue())
        self.assertNotIn(secret, json.dumps(D.load_json(D.LEDGER)))
        return saved["closedTrades"][0]

    def test_fetch_note_omits_a_blocked_symbol(self):
        ledger = {
            "balances": {"equity": 1}, "account": {"startingEquity": 1}, "dailyLog": [],
            "day": {"date": "2026-12-04", "trades": 1, "wins": 0, "losses": 0, "realizedPnl": -1.0, "halted": False},
        }
        D.record_symbol_fetch_failure(
            ledger, datetime.date(2026, 12, 4), "RCL", 100, 160, True, at("2026-12-04T10:45:00-05:00"),
        )
        self.assertNotIn("RCL", json.dumps(ledger))
        note = ledger["dailyLog"][0]["dataNotes"][0]
        self.assertEqual(note["symbol"], "redacted")
        self.assertTrue(note["openPosition"])
        self.assertEqual(note["kind"], "symbol_bar_fetch_failed")

    def test_stop_inside_a_fetch_gap_fills_when_bars_return(self):
        day = datetime.date(2026, 12, 4)
        bars = self._bars(day)
        previous = (D.LEDGER, D.WATCHLIST, D.BOOK, D.chart, shadow.SHADOW)
        try:
            with tempfile.TemporaryDirectory() as gap_dir, tempfile.TemporaryDirectory() as clean_dir:
                gapped = self._run(gap_dir, bars, ("AAA", "ZZZ"))
                clean = self._run(clean_dir, bars, ())
            self.assertEqual(gapped["exitAt"], clean["exitAt"])
            self.assertEqual(gapped["exit"], clean["exit"])
            self.assertEqual(gapped["exitReason"], clean["exitReason"])
            self.assertEqual(gapped["pnl"], clean["pnl"])
        finally:
            D.LEDGER, D.WATCHLIST, D.BOOK, D.chart, shadow.SHADOW = previous
            os.environ.pop("BUYS_FEED_PATH", None)
            os.environ.pop("DT_SHADOW", None)
            os.environ.pop("DT_NOW", None)


class StaleDataHoldTest(unittest.TestCase):
    def test_stale_bars_hold_the_open_position_and_do_not_exit(self):
        day = datetime.date(2026, 12, 4)
        aaa, spy = [], []
        for offset in range(40):
            hour, minute = divmod(9 * 60 + 30 + offset, 60)
            # A low through the stop would exit if these prices were treated as live.
            aaa.append(minute_bar(day, hour, minute, 100.2, 100.4, 98.5, 98.8))
            spy.append(minute_bar(day, hour, minute, 500.0, 500.2, 499.8, 500.1))
        bars = {"AAA": aaa, "SPY": spy}

        def chart(sym, interval="1m", rng="5d", prepost=False):
            return {}, bars[sym]

        opened = minute_bar(day, 9, 40, 100.2, 100.4, 100.0, 100.2)
        ledger = {
            "account": {
                "startingEquity": 1000.0, "openedOn": "2026-11-30", "currency": "USD",
                "createdAt": "2026-12-04T08:00:00-05:00",
            },
            "balances": {
                "cash": 1000.0, "equity": 1000.0, "openNotional": 100.0, "buyingPower": 900.0,
                "versusStartUsd": 0.0, "versusStartPct": 0.0,
                "asOf": "2026-12-04T08:00:00-05:00", "asOfEt": "2026-12-04 8:00 AM ET",
            },
            "day": {
                "date": "2026-12-04", "startEquity": 1000.0, "realizedPnl": 0.0, "trades": 1,
                "wins": 0, "losses": 0, "halted": False, "haltReason": None, "lastProcessedTs": None,
                "lastProcessedBarEt": None, "tradedSymbols": ["AAA"], "maxConcurrent": 1, "blocked": [],
            },
            "openPositions": [{
                "id": "dt-2026-12-04-AAA-1", "symbol": "AAA", "side": "long", "setup": "ORB", "qty": 1,
                "trigger": 100.0, "entry": 100.0, "stop": 99.0, "plannedStop": 99.0, "target": 102.0,
                "initialRiskPerShare": 1.0, "riskUsd": 1.0, "plannedRiskUsd": 5.0, "notional": 100.0,
                "entryTs": opened["t"], "openedAt": "2026-12-04T09:40:00-05:00",
                "openedEt": "2026-12-04 9:40 AM ET", "beMoved": False, "planned": True,
            }],
            "closedTrades": [], "events": [], "dailyLog": [],
        }
        watch = {
            "date": "2026-12-04", "phase": "open", "spy": {"priorTrendUp": True},
            "names": [{"symbol": "AAA", "gapPct": 4.0, "rvol": 3.0, "prevClose": 96.0, "rule201PrevDay": False}],
        }
        previous = (D.LEDGER, D.WATCHLIST, D.BOOK, D.chart)
        try:
            with tempfile.TemporaryDirectory() as tmp:
                os.environ["BUYS_FEED_PATH"] = os.path.join(tmp, "buys.json")
                os.environ["PAPER_DECISION_LOG_DIR"] = tmp
                D.LEDGER = os.path.join(tmp, "ledger.json")
                D.WATCHLIST = os.path.join(tmp, "watchlist.json")
                D.BOOK = tmp
                D.chart = with_daily(chart)
                D.save_json(D.LEDGER, ledger)
                D.save_json(D.WATCHLIST, watch)
                # Last fixture bar is 10:09. At 10:40 those prints are stale.
                events = step_mod.step(at("2026-12-04T10:40:00-05:00"))
                saved = D.load_json(D.LEDGER)
                self.assertEqual(events, [])
                self.assertEqual(len(saved["openPositions"]), 1)
                self.assertEqual(saved["openPositions"][0]["symbol"], "AAA")
                self.assertTrue(saved["openPositions"][0].get("stale"))
                self.assertTrue(saved.get("stale"))
                self.assertEqual(saved["closedTrades"], [])
                self.assertFalse(any(event.get("type") == "exit" for event in saved.get("events") or []))
                self.assertIsNotNone(saved["openPositions"][0].get("last"))
        finally:
            D.LEDGER, D.WATCHLIST, D.BOOK, D.chart = previous
            os.environ.pop("BUYS_FEED_PATH", None)
            os.environ.pop("PAPER_DECISION_LOG_DIR", None)


if __name__ == "__main__":
    unittest.main()
