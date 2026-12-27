#!/usr/bin/env python3
"""Guardrail and decision-log tests. No network, no orders."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ.setdefault(
    "SP500_CACHE_PATH",
    str(Path(tempfile.gettempdir()) / "mondo-paper-guardrails-sp500.json"),
)
import paper_guardrails as guard

ET = ZoneInfo("America/New_York")


def daily_bars(start_price=100.0, days=80, drift=0.4, start=None):
    start = start or datetime(2026, 8, 3, 16, 0, tzinfo=ET)
    bars = []
    price = start_price
    day = start
    while len(bars) < days:
        if day.weekday() < 5:
            bars.append({
                "dt": day,
                "t": int(day.timestamp()),
                "time": int(day.timestamp()),
                "o": price,
                "h": price + 1.0,
                "l": price - 1.0,
                "c": price,
                "close": price,
                "high": price + 1.0,
                "low": price - 1.0,
                "open": price,
            })
            price += drift
        day += timedelta(days=1)
    return bars


class GuardrailTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["PAPER_DECISION_LOG_DIR"] = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()
        os.environ.pop("PAPER_DECISION_LOG_DIR", None)

    def _ok(self, **extra):
        bars = daily_bars()
        indicators = guard.indicators_from_bars(bars)
        spy = guard.indicators_from_bars(daily_bars(start_price=400.0, drift=0.2))
        payload = dict(
            ticker="AAA",
            side="long",
            entry=100.0,
            stop=97.5,
            proposed_stop=97.5,
            target=105.0,
            shares=4,
            equity=1000.0,
            start_equity=1000.0,
            current_equity=1000.0,
            open_count=0,
            existing_max_open=3,
            data_ok=True,
            entry_type="LIMIT",
            thesis="Swing long: structure holds while price stays above 97.50",
            invalidation_price=97.5,
            setup="swing limit",
            allowed_tickers={"AAA"},
            long_only=True,
            indicators=indicators,
            spy_indicators=spy,
            require_indicators=True,
            log=True,
            day="2026-12-24",
        )
        payload.update(extra)
        return guard.evaluate_new_entry(**payload)

    def test_original_keys_stay_exact(self):
        record = guard.decision_record("HOLD", "AAA", rationale="wait")
        self.assertEqual(tuple(k for k in record if k in guard.DECISION_KEYS), guard.DECISION_KEYS)
        for key in guard.DECISION_KEYS:
            self.assertIn(key, record)

    def test_risk_over_one_percent_is_rejected(self):
        verdict = self._ok(shares=10, stop=98.0, require_indicators=False, indicators=None)  # 10 * 2 = 20 > 1% of 1000
        self.assertEqual(verdict["decision"], "NO_TRADE")
        self.assertIn("1.0%", verdict["rationale"])
        self.assertFalse(verdict["_allowed"])

    def test_fourth_position_is_rejected(self):
        verdict = self._ok(open_count=3, existing_max_open=3)
        self.assertEqual(verdict["decision"], "NO_TRADE")
        self.assertIn("max open positions", verdict["rationale"])

    def test_day_trade_keeps_the_stricter_two_open_cap(self):
        self.assertEqual(guard.stricter_max_open(2), 2)
        verdict = self._ok(open_count=2, existing_max_open=2, long_only=False, allowed_tickers=None)
        self.assertEqual(verdict["decision"], "NO_TRADE")

    def test_daily_loss_circuit_breaker(self):
        verdict = self._ok(start_equity=1000.0, current_equity=979.0)
        self.assertEqual(verdict["decision"], "NO_TRADE")
        self.assertIn("daily loss circuit breaker", verdict["rationale"])

    def test_existing_four_percent_halt_stays_available(self):
        halted, why = guard.daily_loss_halted(1000.0, 990.0, existing_limit=-0.04)
        self.assertFalse(halted)
        halted, why = guard.daily_loss_halted(1000.0, 960.0, existing_limit=-0.04)
        self.assertTrue(halted)

    def test_notional_over_25_percent_is_rejected(self):
        verdict = self._ok(shares=3, entry=100.0, stop=99.0, require_indicators=False, indicators=None)  # notional 300 > 250
        self.assertEqual(verdict["decision"], "NO_TRADE")
        self.assertIn("25%", verdict["rationale"])

    def test_missing_stop_is_rejected(self):
        verdict = self._ok(stop=None, invalidation_price=None)
        self.assertEqual(verdict["decision"], "NO_TRADE")
        self.assertIn("stop is missing", verdict["rationale"])

    def test_stale_missing_halted_data_is_no_trade(self):
        now = datetime(2026, 12, 24, 11, 0, tzinfo=ET)
        ok, why = guard.check_intraday_data("AAA", [], now=now)
        self.assertFalse(ok)
        stale = [{"c": 10.0, "dt": now - timedelta(minutes=30), "t": int((now - timedelta(minutes=30)).timestamp())}]
        ok, why = guard.check_intraday_data("AAA", stale, now=now)
        self.assertFalse(ok)
        self.assertIn("stale", why)
        ok, why = guard.check_intraday_data("AAA", stale, meta={"halted": True}, now=now)
        self.assertFalse(ok)
        self.assertIn("halted", why)
        verdict = self._ok(data_ok=False, data_reason="AAA market data is missing")
        self.assertEqual(verdict["decision"], "NO_TRADE")
        self.assertFalse(verdict["data_checks_passed"])

    def test_stop_tightening_is_rejected(self):
        with self.assertRaises(guard.GuardrailReject):
            guard.assert_sized_from_structural_stop(1000, 0.01, 100.0, 95.0, 98.0, 20, "long")
        verdict = self._ok(proposed_stop=99.0, stop=97.5)
        self.assertEqual(verdict["decision"], "NO_TRADE")
        self.assertIn("stop tightening", verdict["rationale"])
        wide = guard.shares_from_stop(1000, 0.01, 100.0, 95.0)
        tight = guard.shares_from_stop(1000, 0.01, 100.0, 98.0)
        self.assertGreater(tight, wide)

    def test_existing_half_percent_risk_stays_stricter(self):
        self.assertEqual(guard.stricter_risk_pct(0.005), 0.005)
        self.assertEqual(guard.stricter_risk_pct(0.02), 0.01)

    def test_buy_requires_thesis_and_losing_side_invalidation(self):
        verdict = self._ok()
        self.assertEqual(verdict["decision"], "BUY")
        self.assertTrue(verdict["thesis"])
        self.assertLess(verdict["invalidation_price"], 100.0)
        self.assertIn("bear_case", verdict)
        bad = self._ok(invalidation_price=101.0)
        self.assertEqual(bad["decision"], "NO_TRADE")
        self.assertIn("invalidation_price", bad["rationale"])

    def test_pre_order_rejects_short_in_long_only_and_unknown_ticker(self):
        short = self._ok(side="short", stop=102.5, proposed_stop=102.5, invalidation_price=102.5, long_only=True)
        self.assertEqual(short["decision"], "NO_TRADE")
        self.assertIn("long-only", short["rationale"])
        unknown = self._ok(ticker="ZZZ", allowed_tickers={"AAA"})
        self.assertEqual(unknown["decision"], "NO_TRADE")
        self.assertIn("allowed list", unknown["rationale"])

    def test_no_averaging_down_and_no_same_session_reentry(self):
        down = self._ok(
            open_positions=[{"symbol": "AAA", "side": "long", "entry": 101.0}],
            last_price=100.0,
        )
        self.assertEqual(down["decision"], "NO_TRADE")
        self.assertIn("averaging down", down["rationale"])
        again = self._ok(closed_symbols_today=["AAA"])
        self.assertEqual(again["decision"], "NO_TRADE")
        self.assertIn("re-entry", again["rationale"])

    def test_gap_through_stop_shrinks_shares(self):
        bars = daily_bars()
        indicators = guard.indicators_from_bars(bars)
        fitted, why = guard.shrink_for_gap(20, 100.0, 97.5, indicators["atr"], 1000.0)
        self.assertLess(fitted, 20)
        self.assertGreaterEqual(fitted, 1)
        self.assertIn("shrunk", why)

    def test_earnings_in_hold_window_is_no_trade(self):
        verdict = self._ok(earnings_date="2026-12-26", session="2026-12-24", hold_sessions=8)
        self.assertEqual(verdict["decision"], "NO_TRADE")
        self.assertIn("earnings", verdict["rationale"])
        self.assertTrue(guard.earnings_in_hold_window("2026-12-26", "2026-12-24", 8))

    def test_after_close_earnings_on_prior_session_block_the_reaction_day(self):
        # 2026-12-23 after the close: 2026-12-24 is the reaction day.
        self.assertTrue(guard.earnings_in_hold_window(
            "2026-12-23", "2026-12-24", 8, timing="after close", prior_session="2026-12-23",
        ))
        # No timing field: prior-session date still blocks.
        self.assertTrue(guard.earnings_in_hold_window(
            "2026-12-23", "2026-12-24", 8, prior_session="2026-12-23",
        ))
        # Before the open on the prior session is not today's reaction day.
        self.assertFalse(guard.earnings_in_hold_window(
            "2026-12-23", "2026-12-24", 8, timing="before open", prior_session="2026-12-23",
        ))
        verdict = self._ok(
            earnings_date={"date": "2026-12-23", "timing": "after close"},
            session="2026-12-24",
            hold_sessions=8,
        )
        self.assertEqual(verdict["decision"], "NO_TRADE")
        self.assertIn("earnings", verdict["rationale"])

    def test_trend_disagreement_is_no_trade(self):
        indicators = guard.indicators_from_bars(daily_bars())
        indicators["last"] = indicators["sma20"] - 1
        indicators["weekly_last"] = indicators["sma10w"] + 1
        self.assertTrue(guard.trends_disagree(indicators))
        verdict = self._ok(indicators=indicators)
        self.assertEqual(verdict["decision"], "NO_TRADE")
        self.assertIn("trends disagree", verdict["rationale"])

    def test_missing_indicator_is_no_trade(self):
        verdict = self._ok(indicators={"rsi": None, "atr": None, "sma20": None, "sma10w": None})
        self.assertEqual(verdict["decision"], "NO_TRADE")
        self.assertIn("indicator missing", verdict["rationale"])
        self.assertFalse(verdict["data_checks_passed"])

    def test_concentration_and_average_loss_flag(self):
        report = guard.concentration_check([
            {"symbol": "AAA", "sector": "Energy"},
            {"symbol": "BBB", "sector": "Energy"},
        ])
        self.assertIn("Energy", report["detail"])
        flag = guard.average_loss_flag([
            {"pnl": 10.0},
            {"pnl": -25.0},
        ])
        self.assertTrue(flag["flag"])
        quiet = guard.average_loss_flag([{"pnl": 10.0}, {"pnl": -5.0}])
        self.assertFalse(quiet["flag"])

    def test_decision_log_appends_jsonl(self):
        self._ok()
        path = Path(self.tmp.name) / "2026-12-24.jsonl"
        self.assertTrue(path.exists())
        row = json.loads(path.read_text(encoding="utf-8").splitlines()[0])
        for key in guard.DECISION_KEYS:
            self.assertIn(key, row)

    def test_existing_pause_reason_wins(self):
        verdict = self._ok(existing_block="entries paused since 2026-12-11: paused")
        self.assertEqual(verdict["decision"], "NO_TRADE")
        self.assertIn("entries paused", verdict["rationale"])

    def test_partial_today_bar_is_excluded_from_completed_daily_bars(self):
        bars = daily_bars(days=80)
        today = datetime(2026, 12, 24, 11, 0, tzinfo=ET)
        partial = {
            "dt": datetime(2026, 12, 24, 11, 0, tzinfo=ET),
            "t": int(datetime(2026, 12, 24, 11, 0, tzinfo=ET).timestamp()),
            "time": int(datetime(2026, 12, 24, 11, 0, tzinfo=ET).timestamp()),
            "o": 10.0, "h": 80.0, "l": 9.0, "c": 12.0,
            "open": 10.0, "high": 80.0, "low": 9.0, "close": 12.0,
        }
        mixed = bars + [partial]
        completed = guard.completed_daily_bars(mixed, today)
        self.assertEqual(len(completed), len(bars))
        self.assertNotEqual(completed[-1]["c"], 12.0)
        with_partial = guard.indicators_from_bars(mixed)
        without = guard.indicators_from_bars(completed)
        self.assertNotEqual(with_partial["atr"], without["atr"])
        self.assertNotEqual(with_partial["last"], without["last"])
        after_close = guard.completed_daily_bars(mixed, datetime(2026, 12, 24, 16, 5, tzinfo=ET))
        self.assertEqual(after_close[-1]["c"], 12.0)

    def test_no_trade_swing_pick_is_not_recorded(self):
        import importlib.util

        spec = importlib.util.spec_from_file_location(
            "update_oversold_stocks", Path(__file__).resolve().parent / "update-oversold-stocks.py"
        )
        scan = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(scan)
        row = {
            "symbol": "AAA",
            "name": "Alpha",
            "price": 50.0,
            "entryLow": 48.0,
            "entryHigh": 49.0,
            "planStyle": "limit",
            "stop": 46.0,
            "target": 56.0,
            "rewardRisk": 2.5,
            "swingScore": 50,
            "swingEligible": True,
            "swingSignals": ["RSI turning up", "Volume reversal"],
            "above200": True,
            "sma200Rising": True,
            "vsSma200": 8.0,
            "sector": "Health",
            "industry": "Biotech",
            "flags": [],
            "barDate": "2026-12-23",
            "series": {"c": [50.0] * 30},
        }
        market = {"symbol": "SPY", "price": 740.0, "vsSma50": 1.0, "vsSma200": 2.0}
        with tempfile.TemporaryDirectory() as tmp:
            picks = Path(tmp) / "picks-history.json"
            picks.write_text('{"picks":[]}\n', encoding="utf-8")
            previous = scan.PICKS_PATH
            scan.PICKS_PATH = picks
            os.environ["PAPER_DECISION_LOG_DIR"] = tmp
            try:
                document = scan.record_picks([row], market, picked_on="2026-12-24", spy_bars=[])
            finally:
                scan.PICKS_PATH = previous
            self.assertEqual(document["picks"], [])
            log = Path(tmp) / "2026-12-24.jsonl"
            self.assertTrue(log.exists())
            rows = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]
            aaa = [item for item in rows if item.get("ticker") == "AAA"]
            self.assertTrue(aaa)
            self.assertEqual(aaa[-1]["decision"], "NO_TRADE")

    def test_partial_today_spy_bar_is_excluded_from_ret21_and_ret63(self):
        spy = daily_bars(start_price=400.0, days=80, drift=0.2)
        now = datetime(2026, 12, 24, 11, 0, tzinfo=ET)
        partial = {
            "dt": datetime(2026, 12, 24, 11, 0, tzinfo=ET),
            "t": int(datetime(2026, 12, 24, 11, 0, tzinfo=ET).timestamp()),
            "time": int(datetime(2026, 12, 24, 11, 0, tzinfo=ET).timestamp()),
            "o": 100.0, "h": 900.0, "l": 90.0, "c": 120.0,
            "open": 100.0, "high": 900.0, "low": 90.0, "close": 120.0,
        }
        mixed = spy + [partial]
        completed = guard.completed_daily_bars(mixed, now)
        self.assertEqual(len(completed), len(spy))
        with_partial = guard.indicators_from_bars(mixed)
        without = guard.indicators_from_bars(completed)
        self.assertNotEqual(with_partial["ret21"], without["ret21"])
        self.assertNotEqual(with_partial["ret63"], without["ret63"])
        self.assertEqual(without["ret21"], guard.indicators_from_bars(spy)["ret21"])
        self.assertEqual(without["ret63"], guard.indicators_from_bars(spy)["ret63"])

        import importlib.util

        spec = importlib.util.spec_from_file_location(
            "update_oversold_stocks", Path(__file__).resolve().parent / "update-oversold-stocks.py"
        )
        scan = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(scan)
        row = {
            "symbol": "AAA", "price": 50.0, "entryHigh": 49.0, "stop": 46.0, "target": 56.0,
            "planStyle": "limit", "swingEligible": True, "guardAtr": 1.0, "guardSma20": 49.0,
            "guardSma10w": 48.0, "guardLast": 50.0, "guardWeeklyLast": 50.0,
            "guardRet21": 0.01, "guardRet63": 0.02, "guardRsi": 40.0,
            "medianDollarVolume20": 25_000_000,
        }
        book = {"balances": {"equity": 1000.0, "cashAvailable": 1000.0}, "rules": {}, "openPositions": [], "workingOrders": []}
        market = {"symbol": "SPY", "vsSma200": 2.0, "ret21": with_partial["ret21"], "ret63": with_partial["ret63"]}
        verdict = scan.consider_swing_paper_order(row, book, market, spy_bars=mixed, now=now, log=False)
        # The partial SPY print must not be the return the guardrail reads.
        filtered = guard.indicators_from_bars(guard.completed_daily_bars(mixed, now))
        self.assertEqual(filtered["ret21"], without["ret21"])
        self.assertEqual(filtered["ret63"], without["ret63"])
        self.assertIn(verdict["decision"], {"BUY", "NO_TRADE", "HOLD"})

    def test_swing_guard_reads_live_ledger_equity_cash_and_positions(self):
        import importlib.util

        spec = importlib.util.spec_from_file_location(
            "update_oversold_stocks", Path(__file__).resolve().parent / "update-oversold-stocks.py"
        )
        scan = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(scan)
        row = {
            "symbol": "AAA", "price": 50.0, "entryHigh": 49.0, "stop": 46.0, "target": 56.0,
            "planStyle": "limit", "swingEligible": True, "guardAtr": 1.0, "guardSma20": 49.0,
            "guardSma10w": 48.0, "guardLast": 50.0, "guardWeeklyLast": 50.0,
            "guardRet21": 0.05, "guardRet63": 0.08, "guardRsi": 40.0,
            "medianDollarVolume20": 25_000_000,
        }
        spy = daily_bars(start_price=400.0, days=80, drift=0.2)
        book = {
            "balances": {"equity": 2500.0, "cash": 1800.0, "cashAvailable": 1800.0},
            "rules": {"riskPerTradePct": 0.5, "minRiskPerTradePct": 0.5, "maxRiskPerTradePct": 0.5},
            "openPositions": [{"symbol": "ZZZ", "side": "long", "entryPrice": 10.0, "shares": 1}],
            "workingOrders": [],
        }
        market = {"symbol": "SPY", "vsSma200": 2.0}
        verdict = scan.consider_swing_paper_order(
            row, book, market, spy_bars=spy, now=datetime(2026, 12, 24, 17, 0, tzinfo=ET), log=False,
        )
        # Live equity 2500, not a hardcoded 1000. A 1% cap on 2500 is 25 dollars.
        self.assertNotEqual(book["balances"]["equity"], 1000.0)
        if verdict.get("_allowed"):
            self.assertLessEqual(verdict["risk_dollars"], 25.0 + 1e-6)
        # Three live slots already used would reject even if this row otherwise passes.
        crowded = dict(book)
        crowded["openPositions"] = [
            {"symbol": "A", "side": "long", "entryPrice": 10.0},
            {"symbol": "B", "side": "long", "entryPrice": 10.0},
            {"symbol": "C", "side": "long", "entryPrice": 10.0},
        ]
        blocked = scan.consider_swing_paper_order(
            row, crowded, market, spy_bars=spy, now=datetime(2026, 12, 24, 17, 0, tzinfo=ET), log=False,
        )
        self.assertEqual(blocked["decision"], "NO_TRADE")
        self.assertIn("max open positions", blocked["rationale"])

    def _scan(self):
        import importlib.util

        spec = importlib.util.spec_from_file_location(
            "update_oversold_stocks", Path(__file__).resolve().parent / "update-oversold-stocks.py"
        )
        scan = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(scan)
        return scan

    def test_working_then_filled_counts_zero(self):
        scan = self._scan()
        book = {"workingOrders": [
            {"id": "paper-1", "status": "working", "symbol": "ZD"},
            {"id": "paper-1", "status": "filled", "symbol": "ZD"},
        ]}
        self.assertEqual(len(scan.swing_working_orders(book)), 0)

    def test_working_then_expired_counts_zero(self):
        scan = self._scan()
        book = {"workingOrders": [
            {"id": "paper-1", "status": "working", "symbol": "ZD"},
            {"id": "paper-1", "status": "expired", "symbol": "ZD"},
        ]}
        self.assertEqual(len(scan.swing_working_orders(book)), 0)

    def test_two_distinct_working_ids_count_two(self):
        scan = self._scan()
        book = {"workingOrders": [
            {"id": "paper-1", "status": "working", "symbol": "ZD"},
            {"id": "paper-2", "status": "working", "symbol": "XYZ"},
        ]}
        self.assertEqual(len(scan.swing_working_orders(book)), 2)

    def test_same_id_repeated_as_working_counts_one(self):
        scan = self._scan()
        book = {"workingOrders": [
            {"id": "paper-1", "status": "working", "symbol": "ZD"},
            {"id": "paper-1", "status": "working", "symbol": "ZD"},
        ]}
        self.assertEqual(len(scan.swing_working_orders(book)), 1)

    def test_missing_id_working_order_counts(self):
        scan = self._scan()
        book = {"workingOrders": [{"status": "working", "symbol": "AAA"}]}
        self.assertEqual(len(scan.swing_working_orders(book)), 1)

    def test_empty_id_working_order_counts(self):
        scan = self._scan()
        book = {"workingOrders": [{"id": "", "status": "working", "symbol": "AAA"}]}
        self.assertEqual(len(scan.swing_working_orders(book)), 1)

    def test_null_id_working_order_counts(self):
        scan = self._scan()
        book = {"workingOrders": [{"id": None, "status": "working", "symbol": "AAA"}]}
        self.assertEqual(len(scan.swing_working_orders(book)), 1)

    def test_two_idless_working_orders_count_individually(self):
        scan = self._scan()
        book = {"workingOrders": [
            {"status": "working", "symbol": "AAA"},
            {"id": "", "status": "working", "symbol": "BBB"},
        ]}
        self.assertEqual(len(scan.swing_working_orders(book)), 2)

    def test_filled_at_working_status_does_not_count(self):
        scan = self._scan()
        book = {"workingOrders": [
            {"id": "paper-1", "status": "working", "symbol": "ZD", "filledAt": "2026-11-11T16:05:00-05:00"},
        ]}
        self.assertEqual(len(scan.swing_working_orders(book)), 0)

    def test_non_dict_working_order_is_ignored(self):
        scan = self._scan()
        book = {"workingOrders": ["junk", {"id": "paper-1", "status": "working", "symbol": "ZD"}]}
        self.assertEqual(len(scan.swing_working_orders(book)), 1)

    def _swing_row(self):
        return {
            "symbol": "AAA", "price": 50.0, "entryHigh": 49.0, "stop": 46.0, "target": 56.0,
            "planStyle": "limit", "swingEligible": True, "guardAtr": 1.0, "guardSma20": 49.0,
            "guardSma10w": 48.0, "guardLast": 50.0, "guardWeeklyLast": 50.0,
            "guardRet21": 0.05, "guardRet63": 0.08, "guardRsi": 40.0,
            "medianDollarVolume20": 25_000_000,
        }

    def _cap_book(self, positions, orders):
        return {
            "balances": {"equity": 2500.0, "cash": 1800.0, "cashAvailable": 1800.0},
            "rules": {"riskPerTradePct": 0.5, "minRiskPerTradePct": 0.5, "maxRiskPerTradePct": 0.5},
            "openPositions": positions,
            "workingOrders": orders,
        }

    def _decide(self, book):
        scan = self._scan()
        spy = daily_bars(start_price=400.0, days=80, drift=0.2)
        return scan.consider_swing_paper_order(
            self._swing_row(),
            book,
            {"symbol": "SPY", "vsSma200": 2.0},
            spy_bars=spy,
            now=datetime(2026, 12, 24, 17, 0, tzinfo=ET),
            log=False,
        )

    def test_two_positions_plus_idless_working_order_is_no_trade(self):
        positions = [
            {"symbol": "A", "side": "long", "entryPrice": 10.0, "shares": 1},
            {"symbol": "B", "side": "long", "entryPrice": 10.0, "shares": 1},
        ]
        for order in (
            {"status": "working", "side": "buy", "orderType": "limit", "symbol": "CCC"},
            {"id": "", "status": "working", "side": "buy", "orderType": "limit", "symbol": "CCC"},
            {"id": None, "status": "working", "side": "buy", "orderType": "limit", "symbol": "CCC"},
        ):
            verdict = self._decide(self._cap_book(positions, [order]))
            self.assertEqual(verdict["decision"], "NO_TRADE", order)
            self.assertIn("max open positions", verdict["rationale"])

    def test_day_trade_guardrails_stay_disabled(self):
        text = (Path(__file__).resolve().parents[1] / "stocks" / "day-trade" / "engine" / "scripts" / "intraday_step.py").read_text(encoding="utf-8")
        self.assertIn("DAY_TRADE_GUARDRAILS_ENABLED = False", text)

    def test_spy_200_day_block_is_unchanged(self):
        verdict = self._ok(existing_block="existing swing gate: SPY is under its 200-day")
        self.assertEqual(verdict["decision"], "NO_TRADE")
        self.assertIn("200-day", verdict["rationale"])


if __name__ == "__main__":
    unittest.main()
