"""Combinatorially Symmetric Cross-Validation (CSCV) Probability of Backtest
Overfitting (PBO).

Reference:
- Bailey, Borwein, Lopez de Prado & Zhu (2017), "The Probability of Backtest
  Overfitting", Journal of Computational Finance 20(4), 39-69 (SSRN 2014).
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations
import math
from typing import Callable

import numpy as np
from scipy.stats import rankdata


@dataclass(frozen=True)
class PBOResult:
    """Output of a CSCV Probability of Backtest Overfitting analysis."""

    pbo: float
    prob_oos_loss: float
    n_subsets: int
    n_combinations: int
    n_obs_used: int
    n_trials: int
    metric: str
    degradation_slope: float
    degradation_intercept: float
    mean_is_best: float
    mean_oos_of_is_best: float
    median_logit: float
    logits: np.ndarray
    oos_relative_ranks: np.ndarray


def _eval_metric(mat: np.ndarray, metric: str) -> np.ndarray:
    """Evaluate performance metric column-wise on a T x N return matrix."""
    if metric == "sharpe":
        means = np.mean(mat, axis=0)
        stds = np.std(mat, axis=0, ddof=1)
        out = np.zeros_like(means, dtype=float)
        nz = stds > 1e-12
        out[nz] = means[nz] / stds[nz]
        return out
    if metric == "mean":
        return np.mean(mat, axis=0)
    if metric == "sortino":
        means = np.mean(mat, axis=0)
        downside = np.minimum(mat, 0.0)
        dd = np.sqrt(np.mean(downside ** 2, axis=0))
        out = np.zeros_like(means, dtype=float)
        nz = dd > 1e-12
        out[nz] = means[nz] / dd[nz]
        return out
    raise ValueError(f"Unknown metric: {metric!r}. Expected 'sharpe', 'mean', or 'sortino'.")


def cscv_pbo(
    returns_matrix: np.ndarray,
    n_subsets: int = 16,
    metric: str = "sharpe",
    max_combinations: int | None = None,
    seed: int = 42,
    metric_fn: Callable[[np.ndarray], np.ndarray] | None = None,
) -> PBOResult:
    """Compute Probability of Backtest Overfitting via CSCV.

    Parameters
    ----------
    returns_matrix : np.ndarray
        2D array of shape (T, N) containing calendar-time returns for N strategy
        configurations over T periods.
    n_subsets : int, default 16
        Even number S of chronological blocks to partition T into. Produces
        C(S, S/2) train/test splits (e.g., S=16 -> 12,870 splits; S=10 -> 252).
    metric : str, default "sharpe"
        Performance metric used to rank strategies: "sharpe", "mean", or "sortino".
    max_combinations : int | None, default None
        Optional cap on number of splits evaluated (randomly sampled without
        replacement using seed when C(S, S/2) exceeds max_combinations).
    seed : int, default 42
        RNG seed used only when max_combinations subsamples splits.
    metric_fn : callable | None, default None
        Optional custom function mapping (T_sub, N) -> (N,) scores.
    """
    m = np.asarray(returns_matrix, dtype=float)
    if m.ndim != 2:
        raise ValueError(f"returns_matrix must be 2D (T x N), got shape {m.shape}")
    t_total, n_trials = m.shape
    if n_trials < 2:
        raise ValueError(f"Need at least 2 trials (columns) for PBO, got {n_trials}")
    if n_subsets < 2 or n_subsets % 2 != 0:
        raise ValueError(f"n_subsets must be an even integer >= 2, got {n_subsets}")
    block_size = t_total // n_subsets
    if block_size < 2:
        raise ValueError(
            f"Not enough rows T={t_total} for n_subsets={n_subsets} "
            f"(need at least {2 * n_subsets} rows so each block has >= 2 observations)."
        )

    # Drop leading remainder rows so all S blocks have identical length
    t_used = block_size * n_subsets
    m_used = m[t_total - t_used :, :]
    blocks = [m_used[i * block_size : (i + 1) * block_size, :] for i in range(n_subsets)]

    half = n_subsets // 2
    total_combos = math.comb(n_subsets, half)
    all_idx = set(range(n_subsets))

    if max_combinations is not None and total_combos > max_combinations:
        rng = np.random.default_rng(seed)
        # Generate unique random combinations deterministically
        chosen: set[tuple[int, ...]] = set()
        while len(chosen) < max_combinations:
            comb = tuple(sorted(rng.choice(n_subsets, size=half, replace=False).tolist()))
            chosen.add(comb)
        split_list = sorted(chosen)
    else:
        split_list = list(combinations(range(n_subsets), half))

    eval_fn = metric_fn if metric_fn is not None else (lambda arr: _eval_metric(arr, metric))

    n_splits = len(split_list)
    logits = np.empty(n_splits, dtype=float)
    rel_ranks = np.empty(n_splits, dtype=float)
    is_best_scores = np.empty(n_splits, dtype=float)
    oos_best_scores = np.empty(n_splits, dtype=float)

    for idx, train_blocks in enumerate(split_list):
        test_blocks = sorted(all_idx.difference(train_blocks))
        j_train = np.vstack([blocks[b] for b in train_blocks])
        j_test = np.vstack([blocks[b] for b in test_blocks])

        r_is = np.asarray(eval_fn(j_train), dtype=float)
        r_oos = np.asarray(eval_fn(j_test), dtype=float)

        n_star = int(np.argmax(r_is))
        is_best_scores[idx] = r_is[n_star]
        oos_best_scores[idx] = r_oos[n_star]

        # Mid-rank ascending in [1, N]; relative rank omega in (0, 1)
        ranks = rankdata(r_oos, method="average")
        omega = float(ranks[n_star]) / float(n_trials + 1)
        rel_ranks[idx] = omega
        logits[idx] = math.log(omega / (1.0 - omega))

    pbo = float(np.mean(logits <= 0.0))
    prob_oos_loss = float(np.mean(oos_best_scores <= 0.0))

    # OLS performance degradation: OOS = intercept + slope * IS
    if np.std(is_best_scores) > 1e-12:
        slope, intercept = np.polyfit(is_best_scores, oos_best_scores, 1)
        slope = float(slope)
        intercept = float(intercept)
    else:
        slope = 0.0
        intercept = float(np.mean(oos_best_scores))

    return PBOResult(
        pbo=pbo,
        prob_oos_loss=prob_oos_loss,
        n_subsets=n_subsets,
        n_combinations=n_splits,
        n_obs_used=t_used,
        n_trials=n_trials,
        metric=metric if metric_fn is None else "custom",
        degradation_slope=slope,
        degradation_intercept=intercept,
        mean_is_best=float(np.mean(is_best_scores)),
        mean_oos_of_is_best=float(np.mean(oos_best_scores)),
        median_logit=float(np.median(logits)),
        logits=logits,
        oos_relative_ranks=rel_ranks,
    )
