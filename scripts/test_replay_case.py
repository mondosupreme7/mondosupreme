#!/usr/bin/env python3
"""PR #406 regression cases: a mixed quote failure must not lose B's D-session outcome.

Self-contained. Can be dropped into scripts/test_paper_settlement.py: it uses that
module's `settle` when present, else loads paper_settlement from argv[1] or
$REPLAY_SCRIPTS. Only the bar source is mocked, via settle_path(fetch=...).

Scenario (A=ZD, B=XYZ, both open or working after the 2026-11-11 mark):
  D   = 2026-11-12: A's bars good, B's quote fails, B's true D bar triggers the event.
  D+1 = 2026-11-13: good bars for both, B's D+1 bar does not trigger it again.
Cases: stop, target, working buy-limit fill, time stop (8 sessions after fill),
limit-order expiry (5-session fill window).
"""
from __future__ import annotations

import copy
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import datetime
from io import StringIO
from pathlib import Path

EASTERN_NAME = "America/New_York"


def at(text):
    return datetime.fromisoformat(text)


def bar(open_, high, low, close):
    return {"open": open_, "high": high, "low": low, "close": close}


def _settle():
    mod = globals().get("settle")
    if mod is not None and hasattr(mod, "settle_path"):
        return mod
    scripts = SCRIPTS or os.environ.get("REPLAY_SCRIPTS") or str(Path(__file__).resolve().parent)
    scripts = str(Path(scripts).resolve())
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    os.environ.setdefault("BUYS_FEED_PATH", str(Path(tempfile.gettempdir()) / "mondo-replay-case-buys.json"))
    os.environ.setdefault("SP500_CACHE_PATH", str(Path(tempfile.gettempdir()) / "mondo-replay-case-sp500.json"))
    import paper_settlement
    return paper_settlement


SCRIPTS = ""

D, D1 = "2026-11-12", "2026-11-13"
FILL_DAY = "2026-11-11"
A_FILL = bar(48.20, 49, 46.10, 47.55)
A_D = bar(47.00, 48.00, 46.80, 47.40)
A_D1 = bar(47.40, 48.20, 47.00, 47.80)


def base_book(settle):
    ledger = Path(settle.__file__).resolve().parents[1] / "stocks" / "paper" / "ledger.json"
    book = json.loads(ledger.read_text(encoding="utf-8"))
    book["events"] = [e for e in book["events"] if e.get("type") not in
                      {"mark", "fill", "exit", "expiry", "stretch_goal_restarted", "stretch_goal_reset"}]
    orders = []
    for order in book.get("workingOrders") or []:
        o = {k: v for k, v in order.items() if k not in {"at", "expiredOn", "reason", "filledOn", "filledAt", "fillPrice", "filled"}}
        o["status"] = "working"
        o.pop("note", None)
        orders.append(o)
    book["workingOrders"] = orders[:1]
    book["openPositions"] = []
    book["closedTrades"] = []
    for key in ("stale", "staleReason", "staleAt"):
        book.pop(key, None)
    return book


def b_order(book, **changes):
    o = copy.deepcopy(book["workingOrders"][0])
    o.update({"id": "paper-test-XYZ", "symbol": "XYZ", "name": "XYZ"})
    o.update(changes)
    return o


def two_positions(settle):
    book = base_book(settle)
    book["workingOrders"].append(b_order(book))
    book, applied = settle.settle_book(
        book, {"ZD": {FILL_DAY: A_FILL}, "XYZ": {FILL_DAY: A_FILL}}, at(FILL_DAY + "T16:30:00-05:00"))
    assert sorted(p["symbol"] for p in book["openPositions"]) == ["XYZ", "ZD"], book["openPositions"]
    return book


def b_working(settle, **changes):
    """A filled on 11-11; B is a working buy limit."""
    book = base_book(settle)
    book, applied = settle.settle_book(book, {"ZD": {FILL_DAY: A_FILL}}, at(FILL_DAY + "T16:30:00-05:00"))
    book["workingOrders"].append(b_order(book, **changes))
    return book


def run(settle, path, now, bars):
    out = StringIO()
    err, code = None, None
    try:
        with redirect_stdout(out):
            code = settle.settle_path(path, at(now), fetch=lambda _s: copy.deepcopy(bars))
    except Exception as error:  # noqa: BLE001
        err = type(error).__name__ + ": " + str(error)
    return {"code": code, "error": err, "log": out.getvalue().strip().replace("\n", " | ")}


def marks(book):
    return [e.get("session") for e in book["events"] if e.get("type") == "mark"]


def events_for(book, symbol, kinds):
    return [{k: e.get(k) for k in ("type", "session", "price")} for e in book["events"]
            if e.get("symbol") == symbol and e.get("type") in kinds]


class MixedQuoteFailureReplayTest(unittest.TestCase):
    maxDiff = None

    def scenario(self, book, a_bars_d, b_true_d, b_d1, later=()):
        """Run D (B missing), D+1 (both good), then any later sessions with good bars."""
        settle = _settle()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "ledger.json"
            path.write_text(settle.dumps(book), encoding="utf-8")
            rd = run(settle, path, D + "T16:30:00-05:00", {"ZD": {FILL_DAY: A_FILL, D: a_bars_d}})
            after_d = json.loads(path.read_text(encoding="utf-8"))
            rd1 = run(settle, path, D1 + "T16:30:00-05:00",
                      {"ZD": {D: a_bars_d, D1: A_D1}, "XYZ": {D: b_true_d, D1: b_d1}})
            later_runs = []
            prev = {D: a_bars_d, D1: A_D1}
            prevb = {D: b_true_d, D1: b_d1}
            for day, a_bar, b_bar in later:
                prev[day] = a_bar
                prevb[day] = b_bar
                later_runs.append((day, run(settle, path, day + "T16:30:00-05:00",
                                            {"ZD": dict(prev), "XYZ": dict(prevb)})))
            final = json.loads(path.read_text(encoding="utf-8"))
        return settle, {"D": dict(rd, marks=marks(after_d)), "D+1": rd1, "later": later_runs}, final

    def report(self, name, runs, final, extra):
        info = dict(runs)
        info["B_events"] = events_for(final, "XYZ", {"fill", "exit", "expiry"})
        info["marks_final"] = marks(final)
        info.update(extra)
        print("REPORT[" + name + "] " + json.dumps(info, default=str))
        return json.dumps(info, default=str)

    def test_mixed_quote_failure_replays_missed_stop(self):
        settle = _settle()
        book = two_positions(settle)
        stop = [p for p in book["openPositions"] if p["symbol"] == "XYZ"][0]["stop"]
        b_d = bar(stop + 1.0, stop + 1.2, stop - 1.25, stop - 0.5)
        b_d1 = bar(stop + 3.0, stop + 3.5, stop + 2.5, stop + 3.2)
        _, runs, final = self.scenario(book, A_D, b_d, b_d1)
        exits = [t for t in final["closedTrades"] if t.get("symbol") == "XYZ"]
        text = self.report("stop", runs, final, {"B_closed": [{k: t.get(k) for k in ("exitReason", "exitPrice", "exitAt")} for t in exits]})
        self.assertTrue(exits, "B's stop hit on D was never filled: " + text)
        self.assertEqual([e["session"] for e in events_for(final, "XYZ", {"exit"})], [D])
        self.assertAlmostEqual(float(exits[0]["exitPrice"]), stop, places=2)

    def test_mixed_quote_failure_replays_missed_target(self):
        settle = _settle()
        book = two_positions(settle)
        target = [p for p in book["openPositions"] if p["symbol"] == "XYZ"][0]["target"]
        b_d = bar(target - 1.0, target + 0.5, target - 1.5, target + 0.2)
        b_d1 = bar(target - 2.0, target - 1.0, target - 2.5, target - 1.5)
        _, runs, final = self.scenario(book, A_D, b_d, b_d1)
        exits = [t for t in final["closedTrades"] if t.get("symbol") == "XYZ"]
        text = self.report("target", runs, final, {"B_closed": [{k: t.get(k) for k in ("exitReason", "exitPrice", "exitAt")} for t in exits]})
        self.assertTrue(exits, "B's target hit on D was never filled: " + text)
        self.assertEqual([e["session"] for e in events_for(final, "XYZ", {"exit"})], [D])

    def test_mixed_quote_failure_replays_missed_limit_fill(self):
        settle = _settle()
        book = b_working(settle, firstEligibleSession=D)
        limit = book["workingOrders"][-1]["limitPrice"]
        b_d = bar(limit + 1.0, limit + 1.5, limit - 0.3, limit + 0.8)   # low through the limit on D
        b_d1 = bar(limit + 1.5, limit + 2.0, limit + 1.0, limit + 1.8)  # no touch on D+1
        _, runs, final = self.scenario(book, A_D, b_d, b_d1)
        fills = events_for(final, "XYZ", {"fill"})
        text = self.report("limit_fill", runs, final, {"B_orders": [(o.get("symbol"), o.get("status")) for o in final["workingOrders"]],
                                                       "B_open": [p["symbol"] for p in final["openPositions"] if p["symbol"] == "XYZ"]})
        self.assertEqual([f["session"] for f in fills], [D], "B's limit fill on D was lost: " + text)

    def _later_quiet(self, start, end):
        settle = _settle()
        days = settle.session_dates(settle.parse_day(start), settle.parse_day(end))
        return [(d.isoformat(), A_D1, bar(47.0, 47.5, 46.8, 47.2)) for d in days]

    def test_mixed_quote_failure_time_stop_not_late(self):
        settle = _settle()
        book = two_positions(settle)
        pos = [p for p in book["openPositions"] if p["symbol"] == "XYZ"][0]
        hold = pos.get("timeStopTradingDaysAfterFill", 8)
        # sessions since fill: 11-12 is 2 ... the time stop is due on the session where count >= hold
        due = None
        for d in settle.session_dates(settle.parse_day(D), settle.parse_day("2026-12-15")):
            if settle.session_count(settle.parse_day(FILL_DAY), d) >= hold:
                due = d.isoformat()
                break
        later = self._later_quiet(D1, "2026-11-30")
        later_days = [x for x in later if x[0] != D1]
        b_quiet = bar(47.0, 47.5, 46.8, 47.2)
        # D is the due session for the time stop? choose fill day so that D is the time-stop session
        # filledOn 11-11, hold 8 -> due session: count(11-11..d) >= 8
        _, runs, final = self.scenario(book, A_D, b_quiet, b_quiet, later=later_days)
        exits = events_for(final, "XYZ", {"exit"})
        text = self.report("time_stop", runs, final, {"time_stop_due": due, "hold": hold,
                                                      "B_closed": [{k: t.get(k) for k in ("exitReason", "exitPrice", "exitAt")} for t in final["closedTrades"] if t.get("symbol") == "XYZ"]})
        self.assertTrue(exits, "B never time-stopped: " + text)
        self.assertLessEqual(exits[0]["session"], due, "B's time stop slipped past " + due + ": " + text)

    def test_mixed_quote_failure_time_stop_due_on_D(self):
        """Backdate B's fill so its time stop falls exactly on D."""
        settle = _settle()
        book = two_positions(settle)
        pos = [p for p in book["openPositions"] if p["symbol"] == "XYZ"][0]
        hold = pos.get("timeStopTradingDaysAfterFill", 8)
        # find fill day f such that session_count(f, D) == hold
        f = settle.parse_day(D)
        while settle.session_count(f, settle.parse_day(D)) < hold:
            f = settle.previous_nyse_session(f)
        pos["filledOn"] = f.isoformat()
        pos["entryAt"] = f.isoformat() + "T16:05:00-05:00"
        later_days = [x for x in self._later_quiet(D1, "2026-11-30") if x[0] != D1]
        b_quiet = bar(47.0, 47.5, 46.8, 47.2)
        _, runs, final = self.scenario(book, A_D, b_quiet, b_quiet, later=later_days)
        exits = events_for(final, "XYZ", {"exit"})
        text = self.report("time_stop_due_D", runs, final, {"B_filledOn": f.isoformat(), "hold": hold,
                                                            "B_closed": [{k: t.get(k) for k in ("exitReason", "exitPrice", "exitAt")} for t in final["closedTrades"] if t.get("symbol") == "XYZ"]})
        self.assertTrue(exits, "B never time-stopped: " + text)
        self.assertEqual(exits[0]["session"], D, "B's time stop due on D slipped: " + text)

    def test_mixed_quote_failure_limit_expiry_due_on_D(self):
        """B working limit never touched; its 5-session fill window ends on D."""
        settle = _settle()
        window = 5
        f = settle.parse_day(D)
        while settle.session_count(f, settle.parse_day(D)) < window:
            f = settle.previous_nyse_session(f)
        book = b_working(settle, firstEligibleSession=f.isoformat(), fillWindowTradingDays=window)
        limit = book["workingOrders"][-1]["limitPrice"]
        b_above = bar(limit + 2.0, limit + 2.5, limit + 1.5, limit + 2.2)
        later_days = [(d, A_D1, b_above) for d, _, _ in self._later_quiet(D1, "2026-11-20") if d != D1]
        _, runs, final = self.scenario(book, A_D, b_above, b_above, later=later_days)
        exp = events_for(final, "XYZ", {"expiry"})
        text = self.report("limit_expiry_due_D", runs, final, {"B_firstEligible": f.isoformat(),
                                                               "B_orders": [(o.get("symbol"), o.get("status"), o.get("expiredOn")) for o in final["workingOrders"]]})
        self.assertTrue(exp, "B's order never expired: " + text)
        self.assertEqual(exp[0]["session"], D, "B's expiry due on D slipped: " + text)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        SCRIPTS = sys.argv[1]
    unittest.main(argv=[sys.argv[0]], verbosity=1)
