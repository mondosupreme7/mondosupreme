"""Unit tests for dsr.py including Bailey & Lopez de Prado (2014) worked examples."""

import math
import unittest
import numpy as np

from _tools.dsr import (
    deflated_sharpe_ratio,
    effective_n_from_corr,
    effective_n_trials,
    expected_max_sharpe,
    haircut_sharpe_bh,
    haircut_sharpe_bonferroni,
    min_backtest_length,
    min_track_record_length,
    probabilistic_sharpe_ratio,
)


class TestDSR(unittest.TestCase):
    def test_bailey_lopez_de_prado_2014_worked_example(self):
        # Canonical worked example from Bailey & Lopez de Prado (2014), JPM 40(5):
        # SR_ann = 2.5, 5 years daily (250 obs/yr -> T = 1250), N = 100 trials,
        # V[SR_ann] = 0.5, skew = -3, raw kurtosis = 10 -> SR0 = 0.1132/day, DSR = 0.9004.
        res = deflated_sharpe_ratio(
            sr=2.5,
            n_obs=1250,
            n_trials=100,
            sr_variance=0.5,
            skew=-3.0,
            kurtosis=10.0,
            periods_per_year=250.0,
        )
        self.assertAlmostEqual(res.sr0_per_period, 0.1132, places=4)
        self.assertAlmostEqual(res.dsr, 0.9004, places=4)
        self.assertGreater(res.psr_vs_zero, 0.99)

    def test_bailey_lopez_de_prado_2014_46_trials_passes_95(self):
        # Same example with N = 46 trials clears the 95% DSR threshold (~0.9505)
        res = deflated_sharpe_ratio(
            sr=2.5,
            n_obs=1250,
            n_trials=46,
            sr_variance=0.5,
            skew=-3.0,
            kurtosis=10.0,
            periods_per_year=250.0,
        )
        self.assertAlmostEqual(res.dsr, 0.9505, places=3)
        self.assertGreater(res.dsr, 0.95)

    def test_psr_symmetry_and_monotonicity(self):
        # When sr == sr0, PSR == 0.5
        self.assertAlmostEqual(probabilistic_sharpe_ratio(0.1, 0.1, 500), 0.5, places=10)
        # Higher sample size increases PSR when sr > sr0
        p1 = probabilistic_sharpe_ratio(0.1, 0.0, 100)
        p2 = probabilistic_sharpe_ratio(0.1, 0.0, 500)
        self.assertGreater(p2, p1)
        # Negative skew and fat tails reduce PSR for positive SR
        p_norm = probabilistic_sharpe_ratio(0.15, 0.0, 500, skew=0.0, kurtosis=3.0)
        p_fat = probabilistic_sharpe_ratio(0.15, 0.0, 500, skew=-2.0, kurtosis=9.0)
        self.assertLess(p_fat, p_norm)

    def test_expected_max_sharpe_monotonic(self):
        self.assertEqual(expected_max_sharpe(1, 0.5), 0.0)
        e10 = expected_max_sharpe(10, 1.0)
        e100 = expected_max_sharpe(100, 1.0)
        e1000 = expected_max_sharpe(1000, 1.0)
        self.assertLess(e10, e100)
        self.assertLess(e100, e1000)

    def test_mintrl_and_minbtl(self):
        # At MinTRL observations, PSR equals 1 - alpha (0.95)
        sr, sr0, skew, kurt = 0.15, 0.05, -1.0, 5.0
        n_req = min_track_record_length(sr, sr0, skew=skew, kurtosis=kurt, alpha=0.05)
        psr_at_req = probabilistic_sharpe_ratio(sr, sr0, int(math.ceil(n_req)), skew=skew, kurtosis=kurt)
        self.assertGreaterEqual(psr_at_req, 0.95)
        self.assertEqual(min_track_record_length(0.05, 0.10), math.inf)

        # MinBTL increases with N trials
        btl10 = min_backtest_length(10, target_sr_ann=1.0, sr_variance_ann=1.0)
        btl100 = min_backtest_length(100, target_sr_ann=1.0, sr_variance_ann=1.0)
        self.assertGreater(btl100, btl10)
        self.assertGreater(btl100, 5.0)

    def test_effective_n_from_corr_extremes_and_blocks(self):
        # Identity -> N
        eye6 = np.eye(6)
        for m in ("participation_ratio", "avg_corr", "cluster"):
            self.assertAlmostEqual(effective_n_from_corr(eye6, method=m), 6.0, places=6)

        # All ones -> 1
        ones6 = np.ones((6, 6))
        for m in ("participation_ratio", "avg_corr", "cluster"):
            self.assertAlmostEqual(effective_n_from_corr(ones6, method=m), 1.0, places=6)

        # 3 independent clusters of 4 identical trials each (N=12 -> N_eff=3)
        block = np.ones((4, 4))
        c12 = np.zeros((12, 12))
        for i in range(3):
            c12[4 * i : 4 * (i + 1), 4 * i : 4 * (i + 1)] = block
        self.assertAlmostEqual(effective_n_from_corr(c12, method="participation_ratio"), 3.0, places=6)
        self.assertAlmostEqual(effective_n_from_corr(c12, method="cluster"), 3.0, places=6)

    def test_effective_n_trials_from_returns(self):
        rng = np.random.default_rng(123)
        f1 = rng.normal(size=400)
        f2 = rng.normal(size=400)
        # 2 independent factors, each duplicated 3 times with tiny noise
        cols = [
            f1 + 0.02 * rng.normal(size=400),
            f1 + 0.02 * rng.normal(size=400),
            f1 + 0.02 * rng.normal(size=400),
            f2 + 0.02 * rng.normal(size=400),
            f2 + 0.02 * rng.normal(size=400),
            f2 + 0.02 * rng.normal(size=400),
        ]
        mat = np.column_stack(cols)
        n_eff = effective_n_trials(mat, method="participation_ratio")
        self.assertAlmostEqual(n_eff, 2.0, delta=0.15)

    def test_haircut_sharpe_bonferroni_and_bh(self):
        # Single trial -> unchanged
        h1 = haircut_sharpe_bonferroni(1.5, n_obs=1260, n_trials=1, periods_per_year=252.0)
        self.assertAlmostEqual(h1, 1.5, places=6)
        # Many trials -> haircut strictly smaller
        h100 = haircut_sharpe_bonferroni(1.5, n_obs=1260, n_trials=100, periods_per_year=252.0)
        self.assertLess(h100, 1.5)
        self.assertGreater(h100, 0.0)
        # BH vs BY (BY is stricter)
        t_stats = [3.5, 2.5, 1.8, 0.9, 0.2]
        bh = haircut_sharpe_bh(t_stats, n_obs=1260, dependent_by=False)
        by = haircut_sharpe_bh(t_stats, n_obs=1260, dependent_by=True)
        self.assertTrue(np.all(by <= bh + 1e-12))


if __name__ == "__main__":
    unittest.main()
