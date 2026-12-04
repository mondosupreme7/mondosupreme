"""Shared paper-only measurement helpers.

Bootstrap means and a promotion bar. Nothing here places an order, changes a
gate, or promotes a variant into a live rule.
"""

from __future__ import annotations

import random

PROMOTION_MIN_SIGNALS = 60
PROMOTION_DRAWS = 2000
PROMOTION_SEED = 20261130


def bootstrap_mean_ci(values, draws=PROMOTION_DRAWS, seed=PROMOTION_SEED):
    """Count, mean, and a percentile bootstrap 95% interval of the mean.

    Fewer than two observations has no interval. The draw is seeded so a
    fixture test and a later rerun of the same sample match.
    """
    sample = []
    for value in values:
        if value is None:
            continue
        try:
            sample.append(float(value))
        except (TypeError, ValueError):
            continue
    count = len(sample)
    if count == 0:
        return {"count": 0, "meanR": None, "ci95": None, "ciLow": None}
    mean = sum(sample) / count
    if count == 1:
        return {"count": 1, "meanR": round(mean, 4), "ci95": None, "ciLow": None}
    rng = random.Random(seed)
    means = []
    for _ in range(draws):
        draw = 0.0
        for _index in range(count):
            draw += sample[rng.randrange(count)]
        means.append(draw / count)
    means.sort()
    low = means[max(0, int(round(0.025 * (draws - 1))))]
    high = means[min(draws - 1, int(round(0.975 * (draws - 1))))]
    return {
        "count": count,
        "meanR": round(mean, 4),
        "ci95": [round(low, 4), round(high, 4)],
        "ciLow": round(low, 4),
    }


def promotion_bar():
    """The written bar. This does not promote anything."""
    return {
        "minSignals": PROMOTION_MIN_SIGNALS,
        "ciLowAbove": 0,
        "promoted": [],
        "rule": (
            "Nothing is promoted to a live rule until a variant has at least 60 signals "
            "and the lower bound of its bootstrap 95% confidence interval is above 0. "
            "This record does not promote anything."
        ),
    }


def eligible_to_promote(summary):
    """True only when the written bar is met. Callers must still not promote."""
    if not isinstance(summary, dict):
        return False
    count = summary.get("count") or 0
    low = summary.get("ciLow")
    if low is None and isinstance(summary.get("ci95"), list) and summary["ci95"]:
        low = summary["ci95"][0]
    try:
        return int(count) >= PROMOTION_MIN_SIGNALS and low is not None and float(low) > 0
    except (TypeError, ValueError):
        return False
