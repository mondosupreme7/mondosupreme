"""Probabilistic & Deflated Sharpe Ratio (Bailey & Lopez de Prado 2012, 2014)
plus Haircut Sharpe Ratios (Harvey & Liu 2015) and Effective-N estimation.

References:
- Bailey & Lopez de Prado (2012), "The Sharpe Ratio Efficient Frontier",
  Journal of Risk 15(2), 3-44.
- Bailey & Lopez de Prado (2014), "The Deflated Sharpe Ratio: Correcting for
  Selection Bias, Backtest Overfitting, and Non-Normality",
  Journal of Portfolio Management 40(5), 94-107.
- Bailey, Borwein, Lopez de Prado & Zhu (2014), "Pseudo-Mathematics and
  Financial Charlatanism: The Effects of Backtest Overfitting on Out-of-Sample
  Performance", Notices of the AMS 61(5), 458-471.
- Harvey & Liu (2015), "Backtesting", Journal of Portfolio Management 42(1), 13-28.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Iterable, Sequence

import numpy as np
from scipy.cluster.hierarchy import fcluster, linkage
from scipy.spatial.distance import squareform
from scipy.stats import norm

EULER_MASCHERONI = 0.5772156649015329


@dataclass(frozen=True)
class DSRResult:
    """Output of a Deflated Sharpe Ratio calculation."""

    dsr: float
    psr_vs_zero: float
    sr0_per_period: float
    sr_per_period: float
    sr_annualized: float | None
    sr0_annualized: float | None
    n_obs: int
    n_trials: float
    sr_variance_per_period: float
    skew: float
    kurtosis: float
    min_track_record_length: float
    min_backtest_length_years: float | None


def _sr_std_factor(sr: float, skew: float, kurtosis: float) -> float:
    """Denominator factor sqrt(1 - skew * sr + ((kurtosis - 1) / 4) * sr^2).

    kurtosis is raw (Pearson) kurtosis where normal = 3.0.
    """
    inner = 1.0 - skew * sr + ((kurtosis - 1.0) / 4.0) * (sr ** 2)
    if inner <= 0.0:
        raise ValueError(
            f"Non-positive variance term ({inner:.6g}) for sr={sr}, "
            f"skew={skew}, kurtosis={kurtosis}. Check that kurtosis is raw (normal=3)."
        )
    return math.sqrt(inner)


def probabilistic_sharpe_ratio(
    sr: float,
    sr0: float,
    n_obs: int,
    skew: float = 0.0,
    kurtosis: float = 3.0,
) -> float:
    """Compute Probabilistic Sharpe Ratio PSR(sr0) in [0, 1].

    Parameters
    ----------
    sr : float
        Observed non-annualized (per-observation) Sharpe ratio.
    sr0 : float
        Benchmark non-annualized Sharpe ratio.
    n_obs : int
        Number of return observations T (must be >= 2).
    skew : float, default 0.0
        Sample skewness of returns.
    kurtosis : float, default 3.0
        Sample raw (Pearson) kurtosis of returns (normal = 3.0).
    """
    if n_obs < 2:
        raise ValueError(f"n_obs must be >= 2, got {n_obs}")
    denom = _sr_std_factor(sr, skew, kurtosis)
    z = (sr - sr0) * math.sqrt(n_obs - 1.0) / denom
    return float(norm.cdf(z))


def expected_max_sharpe(
    n_trials: float,
    sr_variance: float,
    sr_mean: float = 0.0,
) -> float:
    """Expected maximum Sharpe ratio across n_trials independent trials.

    Uses the False Strategy Theorem approximation from Bailey & Lopez de Prado (2014):
        E[max SR] ≈ sr_mean + sqrt(V) * ((1 - γ) * Φ^{-1}(1 - 1/N) + γ * Φ^{-1}(1 - 1/(N*e)))

    Returns sr_mean when n_trials <= 1 or sr_variance == 0.
    """
    if n_trials <= 0:
        raise ValueError(f"n_trials must be > 0, got {n_trials}")
    if sr_variance < 0:
        raise ValueError(f"sr_variance must be >= 0, got {sr_variance}")
    if n_trials <= 1.0 or sr_variance == 0.0:
        return float(sr_mean)
    z1 = float(norm.ppf(1.0 - 1.0 / n_trials))
    z2 = float(norm.ppf(1.0 - 1.0 / (n_trials * math.e)))
    return float(sr_mean + math.sqrt(sr_variance) * ((1.0 - EULER_MASCHERONI) * z1 + EULER_MASCHERONI * z2))


def min_track_record_length(
    sr: float,
    sr0: float = 0.0,
    skew: float = 0.0,
    kurtosis: float = 3.0,
    alpha: float = 0.05,
) -> float:
    """Minimum Track Record Length (MinTRL) in observations for confidence 1 - alpha.

    Returns math.inf if sr <= sr0.
    """
    if not (0.0 < alpha < 1.0):
        raise ValueError(f"alpha must be in (0, 1), got {alpha}")
    if sr <= sr0:
        return math.inf
    z = float(norm.ppf(1.0 - alpha))
    var_factor = _sr_std_factor(sr, skew, kurtosis) ** 2
    return float(1.0 + var_factor * (z / (sr - sr0)) ** 2)


def min_backtest_length(
    n_trials: float,
    target_sr_ann: float = 1.0,
    sr_variance_ann: float = 1.0,
) -> float:
    """Minimum Backtest Length (MinBTL) in years (Bailey et al. 2014).

    Upper bound on years of history required so that the expected maximum
    annualized Sharpe among n_trials zero-skill trials stays below
    target_sr_ann:
        MinBTL = (E[max SR_ann] / target_sr_ann)^2
    """
    if target_sr_ann <= 0:
        raise ValueError(f"target_sr_ann must be > 0, got {target_sr_ann}")
    if n_trials <= 1:
        return 0.0
    emax = expected_max_sharpe(n_trials, sr_variance_ann, sr_mean=0.0)
    return float((emax / target_sr_ann) ** 2)


def deflated_sharpe_ratio(
    sr: float,
    n_obs: int,
    n_trials: float,
    sr_variance: float,
    skew: float = 0.0,
    kurtosis: float = 3.0,
    sr_mean: float = 0.0,
    periods_per_year: float | None = None,
) -> DSRResult:
    """Compute Deflated Sharpe Ratio (DSR) = PSR(E[max SR]).

    If periods_per_year is None (default), sr, sr_variance, and sr_mean are
    interpreted as per-observation (non-annualized) quantities. If
    periods_per_year is given (e.g., 252 or 250 for daily, 12 for monthly),
    sr and sr_mean are interpreted as annualized Sharpe ratios and sr_variance
    as the variance of annualized Sharpe ratios across trials, converted
    internally to per-observation units via sqrt(periods_per_year).
    """
    if periods_per_year is not None:
        if periods_per_year <= 0:
            raise ValueError(f"periods_per_year must be > 0, got {periods_per_year}")
        scale = math.sqrt(periods_per_year)
        sr_per = sr / scale
        sr_var_per = sr_variance / periods_per_year
        sr_mean_per = sr_mean / scale
        sr_ann: float | None = float(sr)
    else:
        sr_per = float(sr)
        sr_var_per = float(sr_variance)
        sr_mean_per = float(sr_mean)
        sr_ann = None

    sr0_per = expected_max_sharpe(n_trials=n_trials, sr_variance=sr_var_per, sr_mean=sr_mean_per)
    dsr_val = probabilistic_sharpe_ratio(sr=sr_per, sr0=sr0_per, n_obs=n_obs, skew=skew, kurtosis=kurtosis)
    psr0_val = probabilistic_sharpe_ratio(sr=sr_per, sr0=0.0, n_obs=n_obs, skew=skew, kurtosis=kurtosis)
    mintrl = min_track_record_length(sr=sr_per, sr0=sr0_per, skew=skew, kurtosis=kurtosis, alpha=0.05)

    if periods_per_year is not None:
        sr0_ann: float | None = float(sr0_per * math.sqrt(periods_per_year))
        minbtl: float | None = (
            min_backtest_length(n_trials, target_sr_ann=sr_ann, sr_variance_ann=sr_variance)
            if sr_ann is not None and sr_ann > 0
            else math.inf
        )
    else:
        sr0_ann = None
        minbtl = None

    return DSRResult(
        dsr=dsr_val,
        psr_vs_zero=psr0_val,
        sr0_per_period=sr0_per,
        sr_per_period=sr_per,
        sr_annualized=sr_ann,
        sr0_annualized=sr0_ann,
        n_obs=int(n_obs),
        n_trials=float(n_trials),
        sr_variance_per_period=sr_var_per,
        skew=float(skew),
        kurtosis=float(kurtosis),
        min_track_record_length=mintrl,
        min_backtest_length_years=minbtl,
    )


def effective_n_from_corr(
    corr: np.ndarray,
    method: str = "participation_ratio",
) -> float:
    """Estimate effective number of independent trials N_eff from an N x N correlation matrix.

    Methods
    -------
    - 'participation_ratio' (default): N^2 / sum(lambda_i^2), where lambda_i are
      eigenvalues of the correlation matrix. Equals N for identity (independent trials)
      and 1 for an all-ones matrix (identical trials). Smooth and parameter-free.
    - 'avg_corr': N / (1 + (N - 1) * max(rho_bar, 0)), where rho_bar is the mean
      off-diagonal correlation.
    - 'cluster': Hierarchical clustering on correlation distance sqrt((1 - rho)/2)
      with Ward linkage, selecting cluster count K in [2, N-1] maximizing mean
      silhouette score (or 1 if mean off-diagonal correlation >= 0.99, or N if <= 0.05).
    """
    c = np.asarray(corr, dtype=float)
    if c.ndim != 2 or c.shape[0] != c.shape[1]:
        raise ValueError(f"corr must be a square 2D array, got shape {c.shape}")
    n = c.shape[0]
    if n <= 1:
        return float(n)

    # Symmetrize and clip numerical drift
    c = 0.5 * (c + c.T)
    np.fill_diagonal(c, 1.0)
    c = np.clip(c, -1.0, 1.0)

    off_diag = c[~np.eye(n, dtype=bool)]
    rho_bar = float(np.mean(off_diag))

    if method == "participation_ratio":
        eigvals = np.linalg.eigvalsh(c)
        eigvals = np.clip(eigvals, 0.0, None)
        denom = float(np.sum(eigvals ** 2))
        if denom <= 0.0:
            return 1.0
        return float(np.clip((float(np.sum(eigvals)) ** 2) / denom, 1.0, float(n)))

    if method == "avg_corr":
        rho_pos = max(rho_bar, 0.0)
        return float(np.clip(n / (1.0 + (n - 1.0) * rho_pos), 1.0, float(n)))

    if method == "cluster":
        if n == 2:
            return 1.0 if rho_bar >= 0.5 else 2.0
        if rho_bar >= 0.99:
            return 1.0
        if float(np.max(np.abs(off_diag))) <= 0.05:
            return float(n)
        dist = np.sqrt(np.clip(0.5 * (1.0 - c), 0.0, 1.0))
        np.fill_diagonal(dist, 0.0)
        condensed = squareform(dist, checks=False)
        z = linkage(condensed, method="ward")
        best_k = 2
        best_sil = -2.0
        for k in range(2, n):
            labels = fcluster(z, t=k, criterion="maxclust")
            if len(np.unique(labels)) < 2:
                continue
            sil = _mean_silhouette(dist, labels)
            if sil > best_sil:
                best_sil = sil
                best_k = k
        return float(best_k)

    raise ValueError(f"Unknown method: {method!r}. Expected 'participation_ratio', 'avg_corr', or 'cluster'.")


def _mean_silhouette(dist: np.ndarray, labels: np.ndarray) -> float:
    """Compute mean silhouette coefficient from a precomputed distance matrix."""
    n = len(labels)
    unique_labels = np.unique(labels)
    sils = np.zeros(n, dtype=float)
    for i in range(n):
        same = labels == labels[i]
        same_count = int(np.sum(same)) - 1
        a = float(np.sum(dist[i, same]) / same_count) if same_count > 0 else 0.0
        b = math.inf
        for lbl in unique_labels:
            if lbl == labels[i]:
                continue
            other = labels == lbl
            b = min(b, float(np.mean(dist[i, other])))
        denom = max(a, b)
        sils[i] = 0.0 if denom == 0.0 else (b - a) / denom
    return float(np.mean(sils))


def effective_n_trials(
    returns_matrix: np.ndarray,
    method: str = "participation_ratio",
) -> float:
    """Estimate effective number of independent trials from a T x N matrix of trial returns."""
    m = np.asarray(returns_matrix, dtype=float)
    if m.ndim != 2:
        raise ValueError(f"returns_matrix must be 2D (T x N), got shape {m.shape}")
    if m.shape[1] <= 1:
        return float(m.shape[1])
    if m.shape[0] < 2:
        raise ValueError(f"Need at least 2 time observations, got {m.shape[0]}")
    # Drop zero-variance columns cleanly by assigning them 0 correlation with others
    stds = np.std(m, axis=0, ddof=1)
    n = m.shape[1]
    corr = np.eye(n, dtype=float)
    active = stds > 0
    if np.sum(active) >= 2:
        sub_corr = np.corrcoef(m[:, active], rowvar=False)
        idx = np.where(active)[0]
        corr[np.ix_(idx, idx)] = np.nan_to_num(sub_corr, nan=0.0)
    return effective_n_from_corr(corr, method=method)


def haircut_sharpe_bonferroni(
    sr_ann: float,
    n_obs: int,
    n_trials: int,
    periods_per_year: float = 252.0,
) -> float:
    """Bonferroni haircut annualized Sharpe ratio (Harvey & Liu 2015).

    Converts sr_ann to a two-sided p-value under normality, multiplies by
    n_trials (capped at 1.0), and maps back to an equivalent annualized Sharpe.
    """
    if n_obs < 2 or n_trials < 1:
        raise ValueError("n_obs must be >= 2 and n_trials >= 1")
    if sr_ann <= 0.0:
        return float(sr_ann)
    years = n_obs / periods_per_year
    t_stat = sr_ann * math.sqrt(years)
    p_single = 2.0 * float(norm.sf(abs(t_stat)))
    p_adj = min(1.0, p_single * n_trials)
    if p_adj >= 1.0:
        return 0.0
    t_adj = float(norm.isf(p_adj / 2.0))
    return float(t_adj / math.sqrt(years))


def haircut_sharpe_bh(
    t_stats: Sequence[float],
    n_obs: int,
    periods_per_year: float = 252.0,
    dependent_by: bool = False,
) -> np.ndarray:
    """Benjamini-Hochberg (or Benjamini-Yekutieli) adjusted haircut Sharpe ratios.

    Given a sequence of trial t-statistics, computes BH (or BY when dependent_by=True)
    adjusted p-values and maps them back to equivalent annualized Sharpe ratios.
    """
    t_arr = np.asarray(t_stats, dtype=float)
    m = len(t_arr)
    if m == 0:
        return np.array([], dtype=float)
    years = n_obs / periods_per_year
    p_vals = 2.0 * norm.sf(np.abs(t_arr))
    order = np.argsort(p_vals)
    ranked_p = p_vals[order]
    c_m = float(np.sum(1.0 / np.arange(1, m + 1))) if dependent_by else 1.0
    adj = np.empty(m, dtype=float)
    running_min = 1.0
    for idx in range(m - 1, -1, -1):
        rank = idx + 1
        val = min(1.0, ranked_p[idx] * m * c_m / rank)
        running_min = min(running_min, val)
        adj[idx] = running_min
    p_adj = np.empty(m, dtype=float)
    p_adj[order] = adj

    haircut = np.zeros(m, dtype=float)
    for i in range(m):
        if p_adj[i] < 1.0 and t_arr[i] > 0:
            haircut[i] = float(norm.isf(p_adj[i] / 2.0)) / math.sqrt(years)
    return haircut
