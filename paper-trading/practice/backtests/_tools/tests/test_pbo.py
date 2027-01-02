"""Unit tests for pbo.py (CSCV Probability of Backtest Overfitting)."""

import math
import unittest
import numpy as np

from _tools.pbo import cscv_pbo


class TestPBO(unittest.TestCase):
    def test_dominant_signal_has_near_zero_pbo(self):
        rng = np.random.default_rng(7)
        t_obs, n_trials = 320, 8
        mat = rng.normal(0.0, 0.01, size=(t_obs, n_trials))
        # Column 0 has genuine, persistent alpha across the entire sample
        mat[:, 0] = rng.normal(0.004, 0.01, size=t_obs)
        res = cscv_pbo(mat, n_subsets=8, metric="sharpe")
        self.assertEqual(res.n_combinations, math.comb(8, 4))
        self.assertLess(res.pbo, 0.05)
        self.assertLess(res.prob_oos_loss, 0.05)
        self.assertGreater(res.median_logit, 0.5)

    def test_pure_noise_has_expected_pbo_near_half(self):
        # Across independent pure-noise draws, expected PBO is ~0.50 (Bailey et al. 2017)
        rng = np.random.default_rng(42)
        pbos = []
        for _ in range(25):
            mat = rng.normal(0.0, 0.01, size=(160, 12))
            res = cscv_pbo(mat, n_subsets=8, metric="sharpe")
            self.assertEqual(res.n_combinations, math.comb(8, 4))
            pbos.append(res.pbo)
        mean_pbo = float(np.mean(pbos))
        self.assertGreater(mean_pbo, 0.42)
        self.assertLess(mean_pbo, 0.58)

    def test_regime_overfit_has_high_pbo(self):
        # Construct N=6 trials where each trial only wins in a single regime block
        # and loses in the complementary half -> high PBO
        rng = np.random.default_rng(99)
        t_obs = 160
        mat = rng.normal(0.0, 0.005, size=(t_obs, 6))
        # Trial 0 spikes in first half, crashes in second half; Trial 1 opposite
        mat[:80, 0] = 0.01
        mat[80:, 0] = -0.01
        mat[:80, 1] = -0.01
        mat[80:, 1] = 0.01
        res = cscv_pbo(mat, n_subsets=8, metric="mean")
        self.assertGreater(res.pbo, 0.65)
        self.assertLess(res.degradation_slope, 0.0)

    def test_max_combinations_subsampling_deterministic(self):
        rng = np.random.default_rng(1)
        mat = rng.normal(0.0, 0.01, size=(320, 6))
        r1 = cscv_pbo(mat, n_subsets=16, max_combinations=100, seed=123)
        r2 = cscv_pbo(mat, n_subsets=16, max_combinations=100, seed=123)
        self.assertEqual(r1.n_combinations, 100)
        self.assertEqual(r1.pbo, r2.pbo)
        np.testing.assert_array_equal(r1.logits, r2.logits)

    def test_invalid_inputs_raise(self):
        mat = np.zeros((100, 4))
        with self.assertRaises(ValueError):
            cscv_pbo(mat, n_subsets=7)  # odd
        with self.assertRaises(ValueError):
            cscv_pbo(mat[:, :1], n_subsets=4)  # < 2 trials


if __name__ == "__main__":
    unittest.main()
