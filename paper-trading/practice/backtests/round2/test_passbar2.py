"""Synthetic self-test for passbar2 (run: python3 -m unittest test_passbar2). No market data."""
import unittest
import numpy as np, pandas as pd
import passbar2 as P

DAYS = pd.bdate_range('2023-01-02', '2025-06-30').strftime('%Y-%m-%d')

def make_run(edge_fn, seed=7):
    cache = {}
    def run(p, start, end):
        key = (p['a'], p['b'])
        if key not in cache:  # one fixed series per param set; windows slice it, so train and test noise are independent
            rng = np.random.default_rng(seed * 1000 + p['a'] * 100 + p['b'])
            cache[key] = pd.DataFrame({'date': np.repeat(DAYS, 2), 'r': rng.normal(edge_fn(p), 1.0, size=len(DAYS) * 2)})
        f = cache[key]
        return f[(f.date >= start) & (f.date <= end)]
    return run

GRID = {'a': [1, 2, 3, 4, 5], 'b': [10, 20, 30]}

class T(unittest.TestCase):
    def test_real_smooth_edge_passes(self):
        run = make_run(lambda p: 0.3)
        self.assertTrue(P.walk_forward(run, GRID, '2023-01-02', '2025-06-30')['PASS'])
        self.assertTrue(P.neighbor_stability(run, GRID, {'a': 3, 'b': 20}, '2023-01-02', '2025-06-30')['PASS'])

    def test_no_edge_fails_walk_forward(self):
        run = make_run(lambda p: 0.0)
        self.assertFalse(P.walk_forward(run, GRID, '2023-01-02', '2025-06-30')['PASS'])

    def test_spike_fails_neighbors(self):
        run = make_run(lambda p: 0.4 if (p['a'], p['b']) == (3, 20) else -0.05)
        nb = P.neighbor_stability(run, GRID, {'a': 3, 'b': 20}, '2023-01-02', '2025-06-30')
        self.assertFalse(nb['PASS']); self.assertEqual(len(nb['neighbors']), 4)

if __name__ == '__main__':
    unittest.main()
