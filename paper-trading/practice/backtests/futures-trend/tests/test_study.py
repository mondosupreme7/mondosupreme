"""Synthetic-data tests for study.py. No real prices are read and no files are written.

Run:  python -m unittest discover -s tests -v      (from the futures-trend folder)
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import study  # noqa: E402

START, END = "2000-09-01", "2015-12-31"
SPAN = (pd.Timestamp("2001-01-01"), pd.Timestamp("2015-12-31"))


def bdays():
    return pd.bdate_range(START, END)


def make_panel(kind: str, seed: int = 1, rolls: bool = True, drift_ann: float = 0.08, vol_ann: float = 0.20):
    """16 synthetic markets. kind='trend': persistent drift regimes; kind='rw': zero-drift random walk.
    Optional roll splices: every ~63 sessions the raw price jumps by a random roll gap that the
    back-adjustment must remove."""
    rng = np.random.default_rng(seed)
    cal = bdays()
    n = len(cal)
    adj, rets, raw, flags = {}, {}, {}, {}
    sd = vol_ann / np.sqrt(study.ANN)
    for j, s in enumerate(study.UNIVERSE):
        eps = rng.normal(0, sd, n)
        if kind == "trend":
            # persistent drift over the whole sample, direction alternating by market
            mu = (drift_ann if j % 2 == 0 else -drift_ann) / study.ANN
        else:
            mu = 0.0
        lr = mu + eps
        a = 100.0 * np.exp(np.cumsum(lr))
        r_true = pd.Series(a, index=cal).pct_change()
        rawp = a.copy()
        fl = np.zeros(n)
        if rolls:
            for k in range(80 + 5 * j, n, 63):
                gap = rng.normal(0, 0.02)
                rawp[:k] = rawp[:k]  # raw splice: earlier raw prices belong to older contracts
                rawp[k:] = rawp[k:] * np.exp(gap)
                fl[k] = 2.0
        adj[s] = pd.Series(a, index=cal)
        rets[s] = r_true
        raw[s] = pd.Series(rawp, index=cal)
        flags[s] = pd.Series(fl, index=cal)
    return dict(cal=cal, adj=pd.DataFrame(adj), rets=pd.DataFrame(rets), raw=pd.DataFrame(raw),
                rollflag=pd.DataFrame(flags))


def zero_cost_run(panel, spec=None):
    return study.run_variant(panel, spec or study.VARIANTS["A1"], SPAN,
                             costs={"base": 0.0, "stress": 0.0, "extra": 0.0}, ticks=False)


class TestHoldoutGuard(unittest.TestCase):
    def test_guard_refuses_2016(self):
        with self.assertRaises(study.HoldoutError):
            study.guard_dates(pd.DatetimeIndex(["2015-12-31", "2016-01-04"]), allow_test=False)
        study.guard_dates(pd.DatetimeIndex(["2015-12-31", "2016-01-04"]), allow_test=True)

    def test_cli_test_run_needs_flag(self):
        self.assertEqual(study.main(["--run", "test"]), 2)

    def test_prereg_hash_locked(self):
        self.assertTrue(study.prereg_ok())


class TestCalendar(unittest.TestCase):
    def test_known_exchange_dates(self):
        cal = pd.bdate_range("2001-01-01", "2001-12-31")
        es = study.expected_rolls("ES=F", cal, pd.Timestamp("2001-01-01"), pd.Timestamp("2001-12-31"))
        self.assertEqual([e for _, _, e in es][0], pd.Timestamp("2001-03-16"))  # third Friday, offset 0
        # Treasuries: June 2001, last business day Fri 2001-06-29; 7 business days before = 2001-06-20; +1 = 06-21
        zn = study.expected_rolls("ZN=F", cal, pd.Timestamp("2001-06-01"), pd.Timestamp("2001-06-30"))
        self.assertEqual(zn[0][1], pd.Timestamp("2001-06-20"))
        self.assertEqual(zn[0][2], pd.Timestamp("2001-06-21"))
        # NG: 3 business days before 2001-05-01 (Tue) = 2001-04-26; +1 = 04-27
        ng = study.expected_rolls("NG=F", cal, pd.Timestamp("2001-04-20"), pd.Timestamp("2001-04-30"))
        self.assertEqual(ng[0][1], pd.Timestamp("2001-04-26"))
        # GC: Feb 2001 third-last business day: Feb 28, 27, 26 -> 2001-02-26
        gc = study.expected_rolls("GC=F", cal, pd.Timestamp("2001-02-01"), pd.Timestamp("2001-02-28"))
        self.assertEqual(gc[0][2], pd.Timestamp("2001-02-26"))


def synthetic_splice(seed=3, gap=0.03, noise=0.002):
    """Front-month splice: futures = reference x slow basis, with a level jump of `gap` (log) at k."""
    rng = np.random.default_rng(seed)
    cal = pd.bdate_range("2003-01-01", "2004-12-31")
    n = len(cal)
    ref = pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 0.01, n))), index=cal)
    basis = np.cumsum(rng.normal(0, 0.0005, n))
    k = n // 2
    fut = ref * np.exp(basis)
    fut.iloc[k:] *= np.exp(gap)
    fut = fut * (1 + rng.normal(0, noise, n))
    return cal, fut, ref, k


class TestRolls(unittest.TestCase):
    def test_detects_synthetic_gap(self):
        cal, fut, ref, k = synthetic_splice()
        vol = pd.Series(1000.0, index=cal)
        log = study.identify_rolls("ES=F", fut, vol, ref, ref, cal[0], cal[-1])
        near = log[(pd.to_datetime(log["expected_roll_date"]) - cal[k]).abs() <= pd.Timedelta(days=4)]
        # the injected gap is not on a calendar roll, so it shows up as displaced for the nearest roll
        self.assertTrue(len(log) > 0)
        b, _ = study.basis(fut, ref, ref)
        J = study.persistent_jumps(b)
        self.assertAlmostEqual(float(J.iloc[k]), 0.03, delta=0.01)
        self.assertIn(near["method"].iloc[0] if len(near) else "jump displaced from calendar",
                      ["price gap", "jump displaced from calendar", "calendar (gap below detection)"])

    def test_ratio_adjustment_continuous(self):
        for gap in (0.05, -0.04):
            for seed in range(5):
                cal, fut, ref, k = synthetic_splice(seed=seed, gap=gap, noise=0.0)
                b, _ = study.basis(fut, ref, ref)
                J = float(study.raw_persistent_change(b).iloc[k])
                self.assertAlmostEqual(J, gap, delta=0.005)
                adj = study.ratio_back_adjust(fut, pd.DataFrame({"splice_date": [cal[k]], "adjust_log": [J]}))
                r_raw = fut.pct_change()
                r_adj = study.adjusted_returns(fut, adj)
                truth = fut.iloc[k] / np.exp(gap) / fut.iloc[k - 1] - 1  # held-contract return on splice day
                self.assertGreater(abs(r_raw.iloc[k] - truth), 0.03)  # raw splice-day return carries the gap
                self.assertAlmostEqual(r_adj.iloc[k], truth, delta=0.002)  # adjusted: gap removed
                others = [i for i in range(1, len(cal)) if i != k]
                np.testing.assert_allclose(r_adj.iloc[others].values, r_raw.iloc[others].values, atol=1e-12)
                # level continuity: adjusted price before the splice is on the new contract's scale
                self.assertAlmostEqual(adj.iloc[k - 1], fut.iloc[k - 1] * np.exp(J), places=9)
                self.assertAlmostEqual(adj.iloc[k], fut.iloc[k], places=9)

    def test_ratio_adjustment_multiple_splices(self):
        cal = pd.bdate_range("2003-01-01", periods=300)
        p = pd.Series(100.0, index=cal)
        ks, gaps = [100, 200], [0.02, -0.03]
        for k, g in zip(ks, gaps):
            p.iloc[k:] *= np.exp(g)
        adj = study.ratio_back_adjust(p, pd.DataFrame({"splice_date": cal[ks], "adjust_log": gaps}))
        r = study.adjusted_returns(p, adj)
        self.assertLess(float(r.iloc[1:].abs().max()), 1e-12)

    def test_calendar_shift_moves_one_session(self):
        cal, fut, ref, k = synthetic_splice()
        a = study.calendar_only_rolls("CL=F", fut, ref, ref, cal[0], cal[-1], 0)
        m = study.calendar_only_rolls("CL=F", fut, ref, ref, cal[0], cal[-1], -1)
        p = study.calendar_only_rolls("CL=F", fut, ref, ref, cal[0], cal[-1], 1)
        ia = [cal.get_loc(pd.Timestamp(d)) for d in a["splice_date"]]
        im = [cal.get_loc(pd.Timestamp(d)) for d in m["splice_date"]]
        ip = [cal.get_loc(pd.Timestamp(d)) for d in p["splice_date"]]
        self.assertEqual([x - 1 for x in ia], im)
        self.assertEqual([x + 1 for x in ia], ip)


class TestBacktest(unittest.TestCase):
    def test_known_trend_positive(self):
        sharpes = []
        for seed in range(5):
            r = zero_cost_run(make_panel("trend", seed))
            sharpes.append(r["sharpe_base"])
            self.assertGreater(r["total_base"], 0)
        self.assertGreater(float(np.mean(sharpes)), 0.5)

    def test_random_walk_near_zero(self):
        sharpes = np.array([zero_cost_run(make_panel("rw", 100 + s))["sharpe_base"] for s in range(40)])
        m = float(sharpes.mean())
        se = float(sharpes.std(ddof=1) / np.sqrt(len(sharpes)))
        self.assertLess(abs(m), 0.25)
        self.assertLess(abs(m), 5 * se + 0.05)

    def test_costs_reduce_returns(self):
        p = make_panel("trend", 2)
        free = zero_cost_run(p)["total_base"]
        base = study.run_variant(p, study.VARIANTS["A1"], SPAN)
        pct_only = study.run_variant(p, study.VARIANTS["A1"], SPAN, ticks=False)
        self.assertLess(pct_only["total_base"], free)
        self.assertLess(base["total_base"], pct_only["total_base"])  # 1 tick per side adds cost
        self.assertLess(base["total_stress"], base["total_base"])
        self.assertLessEqual(base["sharpe_extra"], base["sharpe_stress"])

    def test_roll_costs_charged(self):
        p = make_panel("trend", 3, rolls=False)
        no_rolls = study.run_variant(p, study.VARIANTS["A1"], SPAN)["total_base"]
        q = dict(p)
        q["rollflag"] = pd.DataFrame(0.0, index=p["cal"], columns=p["adj"].columns)
        for k in range(40, len(p["cal"]), 63):
            q["rollflag"].iloc[k] = 2.0
        with_rolls = study.run_variant(q, study.VARIANTS["A1"], SPAN)["total_base"]
        self.assertLess(with_rolls, no_rolls)

    def test_monthly_rebalance_count(self):
        r = zero_cost_run(make_panel("rw", 7))
        self.assertGreaterEqual(r["monthly_rebalances"], 170)
        self.assertLessEqual(r["monthly_rebalances"], 180)

    def test_next_close_execution(self):
        cal = pd.bdate_range("2005-01-03", "2005-03-31")
        ends = study.period_ends(cal, "M")
        W = pd.DataFrame(1.0, index=ends, columns=["X"])
        tg = study.build_targets(W, cal)
        self.assertIn(pd.Timestamp("2005-02-01"), tg)
        self.assertNotIn(pd.Timestamp("2005-01-31"), tg)

    def test_all_variants_and_neighbors_run(self):
        p = make_panel("trend", 4)
        for name, spec in list(study.VARIANTS.items()) + list(study.NEIGHBORS.items()):
            r = zero_cost_run(p, spec)
            self.assertTrue(np.isfinite(r["sharpe_base"]), name)

    def test_gross_cap(self):
        S = pd.DataFrame(1.0, index=pd.bdate_range("2005-01-03", periods=3), columns=study.UNIVERSE)
        sig = pd.DataFrame(0.001, index=S.index, columns=S.columns)  # tiny vol -> huge weights
        W = study.position_weights(S, sig)
        self.assertTrue((W.abs().sum(axis=1) <= study.GROSS_CAP + 1e-12).all())

    def test_metrics_reported(self):
        r = study.run_variant(make_panel("trend", 5), study.VARIANTS["A1"], SPAN)
        for k in ["monthly_rebalances", "sharpe_base", "sharpe_stress", "sharpe_extra", "lb95_day",
                  "lb95_month", "quarters_positive", "quarters", "halves_total"]:
            self.assertIn(k, r)
        self.assertLessEqual(r["lb95_day"], r["mean_daily_base"])


if __name__ == "__main__":
    unittest.main()
