#!/usr/bin/env python3
"""Offline checks for the small-cap harness: window lock, stop fills, delisting exits, frozen costs.
Uses synthetic bars only (no market data)."""
import hashlib, os, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import smallcap_harness as h


def make_panel(bars):
    """bars: list of dicts with date, open, high, low, close for one symbol 'TST', plus SPY calendar."""
    rows = []
    for b in bars:
        rows.append(dict(symbol="TST", ep=1, volume=1e6, **b))
    dates = sorted({b["date"] for b in bars} | set(pd.bdate_range(bars[0]["date"], periods=len(bars) + 3)))
    for d in dates:
        rows.append(dict(symbol="SPY", ep=99, volume=1e6, date=d, open=100.0, high=101.0, low=99.0, close=100.0))
    B = pd.DataFrame(rows)
    B["date"] = pd.to_datetime(B.date)
    for c in ("open", "high", "low", "close"):
        B["a_" + c] = B[c]
    for c in ("cs20", "adv20", "sig20"):
        B[c] = {"cs20": 0.004, "adv20": 5e7, "sig20": 0.02}[c]
    B = B.sort_values(["ep", "date"]).reset_index(drop=True)
    ep = B.ep.to_numpy(); change = np.r_[True, ep[1:] != ep[:-1]]
    sr = np.flatnonzero(change); er = np.r_[sr[1:] - 1, len(B) - 1]; ei = np.cumsum(change) - 1
    B["ep_end"] = er[ei]
    g = B.groupby("ep", sort=False)
    for c in ("close", "adv20", "cs20", "sig20"):
        B["p_" + c] = g[c].shift(1)
    cal = np.sort(B.loc[B.symbol == "SPY", "date"].unique())
    B["cal_ix"] = np.searchsorted(cal, B.date.to_numpy())
    ns = B[B.symbol != "SPY"]
    key = pd.Series(ns.index.to_numpy(), index=pd.MultiIndex.from_arrays([ns.symbol, ns.date]))
    return h.Panel("dev", B, cal, sr, er, ei, key, np.flatnonzero(B.symbol.to_numpy() == "SPY"))


def bar(d, o, hi, lo, c):
    return dict(date=pd.Timestamp(d), open=o, high=hi, low=lo, close=c)


def test_gap_through_stop():
    # close entry day 1 at 100, stop 5% -> 95. Day 3 opens at 90 (gap through) -> fill at 90.
    P = make_panel([bar("2020-01-06", 100, 101, 99, 100), bar("2020-01-07", 100, 101, 98, 99),
                    bar("2020-01-08", 90, 91, 88, 89), bar("2020-01-09", 89, 90, 88, 89)])
    c = h.normalize_candidates(pd.DataFrame({"date": ["2020-01-06"], "symbol": ["TST"], "entry": ["close"],
                                             "exit": ["hold"], "hold_days": [3], "stop_pct": [0.05]}))
    s = h.simulate(P, c, P.rows_for(c.symbol, c.date))
    assert s.exit_reason[0] == "stop", s.exit_reason[0]
    assert abs(s.exit_px[0] - 90) < 1e-9, s.exit_px[0]
    assert abs(s.gross[0] + 0.10) < 1e-9


def test_intraday_stop_fills_at_stop():
    # day 2 trades down to 94 intraday, open 99 above stop -> fill at stop 95.
    P = make_panel([bar("2020-01-06", 100, 101, 99, 100), bar("2020-01-07", 99, 100, 94, 96),
                    bar("2020-01-08", 96, 97, 95, 96), bar("2020-01-09", 96, 97, 95, 96)])
    c = h.normalize_candidates(pd.DataFrame({"date": ["2020-01-06"], "symbol": ["TST"], "entry": ["close"],
                                             "exit": ["hold"], "hold_days": [3], "stop_pct": [0.05]}))
    s = h.simulate(P, c, P.rows_for(c.symbol, c.date))
    assert s.exit_reason[0] == "stop"
    assert abs(s.exit_px[0] - 95) < 1e-9, s.exit_px[0]


def test_short_gap_stop():
    P = make_panel([bar("2020-01-06", 100, 101, 99, 100), bar("2020-01-07", 106, 107, 105, 106),
                    bar("2020-01-08", 106, 107, 105, 106)])
    c = h.normalize_candidates(pd.DataFrame({"date": ["2020-01-06"], "symbol": ["TST"], "side": ["short"], "entry": ["close"],
                                             "exit": ["hold"], "hold_days": [2], "stop_pct": [0.05]}))
    s = h.simulate(P, c, P.rows_for(c.symbol, c.date))
    assert s.exit_reason[0] == "stop" and abs(s.exit_px[0] - 106) < 1e-9
    assert abs(s.gross[0] + 0.06) < 1e-9


def test_delisted_exit_last_close():
    # series ends on day 2 at close 80; hold 5 -> exit at last close 80.
    P = make_panel([bar("2020-01-06", 100, 101, 99, 100), bar("2020-01-07", 90, 91, 79, 80)])
    c = h.normalize_candidates(pd.DataFrame({"date": ["2020-01-06"], "symbol": ["TST"], "entry": ["close"],
                                             "exit": ["hold"], "hold_days": [5]}))
    s = h.simulate(P, c, P.rows_for(c.symbol, c.date))
    assert s.exit_reason[0] == "delisted_last_close", s.exit_reason[0]
    assert abs(s.gross[0] + 0.20) < 1e-9


def test_overnight_and_intraday():
    P = make_panel([bar("2020-01-06", 100, 101, 99, 100), bar("2020-01-07", 102, 104, 101, 103)])
    c = h.normalize_candidates(pd.DataFrame({"date": ["2020-01-06"], "symbol": ["TST"], "entry": ["close"], "exit": ["overnight"]}))
    s = h.simulate(P, c, P.rows_for(c.symbol, c.date))
    assert abs(s.gross[0] - 0.02) < 1e-9, s.gross[0]
    c = h.normalize_candidates(pd.DataFrame({"date": ["2020-01-07"], "symbol": ["TST"], "entry": ["open"], "exit": ["intraday"]}))
    s = h.simulate(P, c, P.rows_for(c.symbol, c.date))
    assert abs(s.gross[0] - (103 / 102 - 1)) < 1e-9
    c = h.normalize_candidates(pd.DataFrame({"date": ["2020-01-06"], "symbol": ["TST"], "entry": ["next_open"], "exit": ["hold"], "hold_days": [1]}))
    s = h.simulate(P, c, P.rows_for(c.symbol, c.date))
    assert abs(s.gross[0] - (103 / 102 - 1)) < 1e-9


def test_frozen_cost():
    # frozen formula: max(0.10%, 1.5*cs20/2 + 0.10*sigma*sqrt(order/adv))
    got = float(h.cost_side(np.array([0.01]), np.array([0.03]), 10000.0, np.array([1e7]))[0])
    exp = max(0.001, 1.5 * 0.005 + 0.10 * 0.03 * np.sqrt(10000 / 1e7))
    assert abs(got - exp) < 1e-12
    floor = float(h.cost_side(np.array([0.0]), np.array([0.0]), 200.0, np.array([1e9]))[0])
    assert abs(floor - 0.001) < 1e-12


def test_lock():
    try:
        h.check_window("test")
        raise AssertionError("test window should be locked")
    except h.TestWindowLocked:
        pass
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "PREREG.md")
        open(p, "w").write("prereg\n")
        sha = hashlib.sha256(b"prereg\n").hexdigest()
        try:
            h.check_window("test", True, p, sha)
            raise AssertionError("uncommitted PREREG should be refused")
        except h.TestWindowLocked:
            pass
        env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
        subprocess.run(["git", "init", "-q", d], check=True)
        subprocess.run(["git", "-C", d, "add", "PREREG.md"], check=True)
        subprocess.run(["git", "-C", d, "commit", "-qm", "prereg"], check=True, env=env)
        h.check_window("test", True, p, sha)  # committed and matching: allowed
        try:
            h.check_window("test", True, p, "0" * 64)
            raise AssertionError("wrong sha should be refused")
        except h.TestWindowLocked:
            pass
        open(p, "a").write("edit\n")
        try:
            h.check_window("test", True, p, hashlib.sha256(open(p, "rb").read()).hexdigest())
            raise AssertionError("modified PREREG should be refused")
        except h.TestWindowLocked:
            pass
    h.check_window("dev")


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print("ok", t.__name__)
    print(len(tests), "tests passed")
