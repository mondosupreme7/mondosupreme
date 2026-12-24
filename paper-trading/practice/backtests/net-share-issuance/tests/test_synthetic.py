#!/usr/bin/env python3
"""Synthetic dry run of the net share issuance pipeline. SYNTHETIC DATA ONLY, not results.

Usage: python3 tests/test_synthetic.py [--edge planted|none] [--seed 20261221] [--tag NAME]
Builds a fake universe (~500 tickers, 2016-01..2026-11) with its own seed, separate from the
Addendum C control seed, and runs study.run(). Output goes to scratch/synthetic_<tag>/ (git-ignored).
"""
import os, sys, argparse
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import study
from study import Panel


def make_synthetic(edge='none', seed=20261221):
    rng = np.random.default_rng(seed)          # synthetic-data seed, separate from CONTROL_SEED
    N = 500
    tickers = sorted(f'S{i:03d}' for i in range(N))
    reb = pd.date_range('2015-12-31', '2026-10-31', freq='ME')
    months = [(d + pd.offsets.MonthBegin(1)).strftime('%Y-%m') for d in reb]
    T = len(months)
    # persistent latent issuance and size
    latent = rng.normal(0, 1, N)
    size = rng.normal(0, 1.2, N)
    mret = rng.normal(0.008, 0.040, T)          # market factor
    beta = rng.normal(1.0, 0.25, N)
    idio_sd = rng.uniform(0.04, 0.09, N)
    member = np.ones((T, N), bool)
    # membership churn: a few names leave / join over time
    for i in range(N):
        if rng.random() < 0.08:
            a = rng.integers(0, T)
            if rng.random() < 0.5:
                member[a:, i] = False
            else:
                member[:a, i] = False
    priced = member & (rng.random((T, N)) > 0.005)
    mcap = np.exp(size[None, :] + np.cumsum(rng.normal(0, 0.05, (T, N)), axis=0)) * 1e10
    ni = np.zeros((T, N)); ni24 = np.zeros((T, N))
    for t in range(T):
        latent = 0.9 * latent + rng.normal(0, 0.4, N)
        ni[t] = 0.03 * latent + rng.normal(-0.01, 0.03, N)
        ni24[t] = 0.05 * latent + rng.normal(-0.02, 0.05, N)
    # missing NI: ~5%, plus a block of months pushed under 90% to exercise the bounded rule
    miss = rng.random((T, N)) < 0.05
    for t, m in enumerate(months):
        if m in ('2017-05', '2017-06'):
            miss[t] |= rng.random(N) < 0.12
    ni = np.where(miss, np.nan, ni)
    ni24 = np.where(miss | (rng.random((T, N)) < 0.03), np.nan, ni24)
    # returns; planted edge: high issuance -> lower next-month return
    z = np.where(np.isnan(ni), 0.0, ni)
    z = (z - np.nanmean(z)) / np.nanstd(z)
    load = 0.012 if edge == 'planted' else 0.0
    ret = mret[:, None] * beta[None, :] + rng.normal(0, 1, (T, N)) * idio_sd[None, :] - load * z
    exitret = ret * rng.uniform(0, 1, (T, N))
    stop = rng.random((T, N)) < 0.002
    ret = np.where(stop, np.nan, ret)
    spy_w = np.where(priced, mcap, 0)
    spy = np.nansum(spy_w * np.nan_to_num(ret), axis=1) / spy_w.sum(axis=1)
    rf = np.full(T, 0.0015)
    return Panel(months=months, reb=[d.strftime('%Y-%m-%d') for d in reb], tickers=tickers, member=member,
                 priced=priced, ret=ret, exitret=exitret, mcap=mcap, ni=ni, ni24=ni24, spy=spy, rf=rf,
                 label=f'SYNTHETIC (edge={edge}, synthetic seed={seed})')



def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--edge', choices=['planted', 'none'], default='none')
    ap.add_argument('--seed', type=int, default=20261221)
    ap.add_argument('--tag', default=None)
    a = ap.parse_args()
    P = make_synthetic(a.edge, a.seed)
    tag = a.tag or a.edge
    print(study.run(P, os.path.join(study.SCRATCH, f'synthetic_{tag}'), synthetic=True))


if __name__ == '__main__':
    main()
