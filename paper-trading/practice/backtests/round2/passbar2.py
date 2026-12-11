"""Round 2 pass-bar additions: walk-forward and neighbor-parameter stability. These are ADDED required conditions;
the existing bar in dt-backtest/scripts/evaluate.py (n>=150, expR>=+0.20R, day-clustered CI low>0, positive at 0.10%,
most quarters positive) is unchanged and still applies. See PASS-BAR.md. Paper only, not advice.

A study supplies   run(params: dict, start: 'YYYY-MM-DD', end: 'YYYY-MM-DD') -> DataFrame with columns date, r
(r already net of 0.05% per side) and a grid {param: [ordered values]}. Nothing here reads the forward holdout:
callers pass an end date before the holdout start."""
import itertools
import numpy as np
import pandas as pd
from r2lib import clustered_ci

# Thresholds, fixed before any candidate is scored with them.
WF_TRAIN_MONTHS, WF_TEST_MONTHS = 6, 3        # rolling train window, out-of-sample segment, step = test length
WF_MIN_TRAIN_TRADES = 30                      # a param set needs this many train trades to be selectable
WF_MIN_POOLED_EXPR = 0.10                     # pooled OOS expectancy floor (R)
NB_MIN_TRADES = 50                            # a neighbor with fewer trades is unproven, which fails
NB_MIN_RATIO = 0.5                            # each neighbor expR must be >= this share of the center's expR
NB_FLOOR = 0.0                                # and strictly above this


def _months(start, end, step):
    d = pd.Timestamp(start)
    while d < pd.Timestamp(end):
        yield d
        d = d + pd.DateOffset(months=step)


def _grid_points(grid):
    keys = list(grid)
    for combo in itertools.product(*(grid[k] for k in keys)):
        yield dict(zip(keys, combo))


def walk_forward(run, grid, start, end):
    """Rolling refit: on each train window pick the param set with the best expR (min trades), then score the next
    WF_TEST_MONTHS out of sample with it. Pass = pooled OOS expR >= WF_MIN_POOLED_EXPR, pooled day-clustered 95% CI
    lower bound > 0, and more than half of the OOS segments with expR > 0."""
    segs, pooled = [], []
    first_test = pd.Timestamp(start) + pd.DateOffset(months=WF_TRAIN_MONTHS)
    for t0 in _months(first_test, end, WF_TEST_MONTHS):
        tr0 = t0 - pd.DateOffset(months=WF_TRAIN_MONTHS)
        t1 = min(t0 + pd.DateOffset(months=WF_TEST_MONTHS) - pd.Timedelta(days=1), pd.Timestamp(end))
        best, best_e = None, -np.inf
        for p in _grid_points(grid):
            tr = run(p, tr0.strftime('%Y-%m-%d'), (t0 - pd.Timedelta(days=1)).strftime('%Y-%m-%d'))
            if len(tr) >= WF_MIN_TRAIN_TRADES and tr.r.mean() > best_e:
                best, best_e = p, float(tr.r.mean())
        if best is None:
            segs.append(dict(test=[t0.strftime('%Y-%m-%d'), t1.strftime('%Y-%m-%d')], params=None, n=0, expR=None))
            continue
        te = run(best, t0.strftime('%Y-%m-%d'), t1.strftime('%Y-%m-%d'))
        pooled.append(te[['date', 'r']])
        segs.append(dict(test=[t0.strftime('%Y-%m-%d'), t1.strftime('%Y-%m-%d')], params=best, trainExpR=round(best_e, 4),
                         n=int(len(te)), expR=round(float(te.r.mean()), 4) if len(te) else None))
    P = pd.concat(pooled) if pooled else pd.DataFrame(columns=['date', 'r'])
    stats = clustered_ci(P.date, P.r)
    pos = sum(1 for s in segs if (s['expR'] or 0) > 0)
    checks = {f'pooled OOS expR>={WF_MIN_POOLED_EXPR}': (stats['meanR'] or -1) >= WF_MIN_POOLED_EXPR,
              'pooled OOS CI low>0': bool(stats['ci95'] and stats['ci95'][0] > 0),
              f'OOS segments positive {pos}/{len(segs)} (most)': pos > len(segs) / 2}
    return dict(segments=segs, pooled=stats, checks=checks, PASS=all(checks.values()))


def neighbor_stability(run, grid, center, start, end):
    """Every neighbor one grid step away on one axis (others held) must have >= NB_MIN_TRADES trades and
    expR > NB_FLOOR and >= NB_MIN_RATIO x center expR, on the same window used to choose the center."""
    c = run(center, start, end); ce = float(c.r.mean()) if len(c) else float('nan')
    rows = []
    for k, vals in grid.items():
        i = vals.index(center[k])
        for j in (i - 1, i + 1):
            if 0 <= j < len(vals):
                p = dict(center); p[k] = vals[j]
                t = run(p, start, end); e = float(t.r.mean()) if len(t) else None
                ok = len(t) >= NB_MIN_TRADES and e is not None and e > NB_FLOOR and ce > 0 and e >= NB_MIN_RATIO * ce
                rows.append(dict(param=k, value=vals[j], n=int(len(t)), expR=round(e, 4) if e is not None else None, ok=bool(ok)))
    checks = {'center expR>0': ce > 0, f'all {len(rows)} neighbors stable': bool(rows) and all(r['ok'] for r in rows)}
    return dict(center=center, centerN=int(len(c)), centerExpR=round(ce, 4), neighbors=rows, checks=checks, PASS=all(checks.values()))


def combined(main_pass_bar, wf, nb):
    """Final verdict: the unchanged main bar AND walk-forward AND neighbor stability."""
    return dict(mainBar=bool(main_pass_bar), walkForward=wf['PASS'], neighborStability=nb['PASS'],
                PASS=bool(main_pass_bar) and wf['PASS'] and nb['PASS'])
