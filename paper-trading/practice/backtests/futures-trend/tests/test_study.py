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


class TestAmendment2(unittest.TestCase):
    """Amendment 2 (Director-approved 2026-12-24 11:08 AM ET). Synthetic data only."""

    def test_prereg_lock_refuses_old_or_edited_prereg(self):
        import hashlib
        import tempfile
        self.assertTrue(study.prereg_ok())
        self.assertEqual(study.PREREG_SHA256,
                         hashlib.sha256((Path(study.__file__).parent / "PREREG.md").read_bytes()).hexdigest())
        with tempfile.TemporaryDirectory() as d:
            old = Path(d) / "PREREG.md"
            cur = (Path(study.__file__).parent / "PREREG.md").read_bytes()
            old.write_bytes(cur.split(b"\n## Amendment 2")[0])  # text before Amendment 2
            self.assertFalse(study.prereg_ok(old))
            old.write_bytes(cur + b"x")
            self.assertFalse(study.prereg_ok(old))

    def test_vol_floor_value(self):
        self.assertEqual(study.VOL_FLOOR_ANN, 0.05)

    def test_a5_signal_floors_60d_vol(self):
        cal = pd.bdate_range("2005-01-03", periods=400)
        adj = pd.Series(100.0 * np.exp(np.linspace(0, 0.02, len(cal))), index=cal)  # +2% over the path
        dates = pd.DatetimeIndex([cal[-1]])
        tiny = pd.Series(0.001, index=cal)
        got = study.signal_at(adj, dates, "volscaled", (12,), tiny).iloc[0]
        now = study._asof(adj, dates)[0]
        past = study._asof(adj, dates - pd.DateOffset(months=12))[0]
        ret = now / past - 1.0
        self.assertAlmostEqual(got, float(np.clip(ret / 0.05, -1, 1)), places=12)
        self.assertLess(abs(got), 1.0)  # unfloored, 0.001 vol would clip to 1
        big = pd.Series(0.20, index=cal)
        got_big = study.signal_at(adj, dates, "volscaled", (12,), big).iloc[0]
        self.assertAlmostEqual(got_big, float(np.clip(ret / 0.20, -1, 1)), places=12)

    def _capture_sizing_sigma(self, panel, spec):
        seen = []
        orig = study.position_weights

        def spy(signals, sigma_ann, *a, **k):
            seen.append(sigma_ann.copy())
            return orig(signals, sigma_ann, *a, **k)
        study.position_weights = spy
        try:
            study.run_variant(panel, spec, SPAN, costs={"base": 0.0}, ticks=False)
        finally:
            study.position_weights = orig
        return seen[0]

    def test_sizing_floors_60d_vol_only(self):
        p = make_panel("rw", 11, vol_ann=0.01)  # 1%/yr vol: every 60-day estimate is far below 5%
        raw60 = study.sigma_ann(p["rets"], 60).ffill()
        self.assertLess(float(np.nanmax(raw60.values)), 0.05)
        used = self._capture_sizing_sigma(p, study.VARIANTS["A1"])
        self.assertTrue((used.fillna(0.05) >= 0.05 - 1e-15).all().all())
        used5 = self._capture_sizing_sigma(p, study.VARIANTS["A5"])
        self.assertTrue((used5.fillna(0.05) >= 0.05 - 1e-15).all().all())
        # 40/90-day neighbor windows are not 60-day divisions: left unfloored
        for k in ("A1_vol40", "A1_vol90"):
            u = self._capture_sizing_sigma(p, study.NEIGHBORS[k])
            self.assertLess(float(np.nanmax(u.values)), 0.05, k)

    def test_sizing_floor_leaves_normal_vol_unchanged(self):
        p = make_panel("rw", 12, vol_ann=0.20)
        raw60 = study.sigma_ann(p["rets"], 60).ffill()
        used = self._capture_sizing_sigma(p, study.VARIANTS["A1"])
        ends = study.period_ends(p["cal"], "M")
        exp = raw60.reindex(ends)
        np.testing.assert_allclose(used.where(exp >= 0.05).values, exp.where(exp >= 0.05).values,
                                   equal_nan=True)

    def test_random_sign_bar_is_95th_percentile(self):
        rs = dict(median=0.10, p95=0.60)
        self.assertFalse(study.beats_random_sign(0.30, rs))  # beats median, not the 95th percentile
        self.assertFalse(study.beats_random_sign(0.60, rs))  # equal is not strictly above
        self.assertTrue(study.beats_random_sign(0.61, rs))
        self.assertFalse(study.beats_random_sign(float("nan"), rs))
        self.assertEqual(study.RANDOM_SIGN_BAR_PCT, 95)

    def test_amendment1_flip_if_either_metric_nonpositive(self):
        prim = {"dev": dict(sharpe_stress=0.5)}
        ok = dict(sharpe_stress=0.3, mean_daily_stress=0.001)
        cases = {
            "sharpe_zero": dict(sharpe_stress=0.0, mean_daily_stress=0.001),
            "mean_zero": dict(sharpe_stress=0.3, mean_daily_stress=0.0),
            "sharpe_neg": dict(sharpe_stress=-0.1, mean_daily_stress=0.001),
            "mean_neg": dict(sharpe_stress=0.3, mean_daily_stress=-0.001),
        }
        self.assertTrue(study.amendment1_check(prim, {"dev": {-1: ok, 1: ok}})["passes"])
        for name, bad in cases.items():
            for shift in (-1, 1):
                shifted = {-1: ok, 1: ok, shift: bad}
                res = study.amendment1_check(prim, {"dev": shifted})
                self.assertFalse(res["passes"], (name, shift))
                self.assertEqual(res["flips"], [("dev", shift)])


if __name__ == "__main__":
    unittest.main()
