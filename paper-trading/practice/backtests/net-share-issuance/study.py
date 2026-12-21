#!/usr/bin/env python3
"""Net share issuance study. PAPER ONLY, simulated money, not advice.

Pre-registration: PREREG.md (committed first, before any result), with Addenda A, B and C.
Addendum A: the PRIMARY test is the random same-size exclusion control; SPY comparisons are
secondary, labeled UNDERPOWERED, and still required. Addendum C fixes the random-control stream.

Usage:
  python3 study.py --synthetic [--edge planted|none] [--seed 20261221] [--tag NAME]
      Full pipeline on SYNTHETIC data only. Output goes to scratch/synthetic_<tag>/ (git-ignored).
  python3 study.py real
      The real run (Dec 26). Builds the point-in-time panel from recorded inputs, screens dev
      2016-01..2020-12 first and runs test 2021-01..2026-11 only if dev passes.

Mechanics (PREREG section 4):
  - Rebalance date d = last session of each month, 2015-12 .. 2026-10 (holding months 2016-01 .. 2026-11).
  - Eligible = PIT member on d with a price on d and a valid NI. Coverage = eligible / members.
  - P0 excludes eligible names with NI >= the 80th percentile (linear) of eligible NI that month.
  - Weights: split-adjusted close x split-adjusted shares (market cap), fully invested.
  - Trade at the next session's open after d; holding month runs open to open; weights drift within
    the month and reset to target at the next rebalance.
  - A held name that stops trading exits at its last available close; proceeds are spread over the
    remaining names in proportion to their drifted weights (cost charged on those trades).
  - Cost = c x traded notional, traded notional = sum |target value - drifted value| over all names,
    including the initial buy from cash. SPY pays its initial buy only.
  - Random control (Addendum C): one numpy.random.default_rng(20261226) for the whole run; months in
    calendar order; within a month draws 1..1000, each rng.choice(eligible sorted by ticker, k,
    replace=False), k = number P0 excludes that month. Each draw is its own cap-weighted
    exclusion portfolio with the same dates and costs. P3 (quarterly) reuses the same paths, holding
    between its quarterly rebalances.
  - Sharpe = mean/sd of monthly excess returns over T-bills x sqrt(12); CAGR from monthly returns.
"""
import sys, os, io, json, gzip, hashlib, argparse
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
SCRATCH = os.path.join(HERE, 'scratch')
CONTROL_SEED = 20261226
N_DRAWS = 1000
COSTS = [0.0005, 0.0010, 0.0015]
VC = 0.0010
DEV = ('2016-01', '2020-12')
TEST = ('2021-01', '2026-11')
HALF1 = ('2021-01', '2023-12')
HALF2 = ('2024-01', '2026-11')
RECENT = ('2025-07', '2026-11')
VARIANTS = ['P0', 'P1', 'P2', 'P3', 'P4', 'P5']


# ----------------------------------------------------------------------------- panel container
class Panel:
    """Monthly point-in-time panel.
    months: list of holding-month labels 'YYYY-MM' (len T)
    reb: list of rebalance dates d (len T)
    tickers: sorted list of all tickers (len N)
    member[t, i], priced[t, i]: bool
    ret[t, i]: holding-month total return (open after d -> open after next month end); NaN if the
               name stopped trading during the holding month
    exitret[t, i]: return from entry open to the last available close (used when ret is NaN)
    mcap[t, i]: market cap known at d
    ni[t, i], ni24[t, i]: issuance signals (NaN = missing)
    spy[t], rf[t]: SPY holding-month total return, T-bill monthly return
    """
    def __init__(self, **kw):
        self.__dict__.update(kw)
        self.T = len(self.months)
        self.N = len(self.tickers)


# ----------------------------------------------------------------------------- synthetic data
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


# ----------------------------------------------------------------------------- selection rules
def eligible_mask(P, t):
    return P.member[t] & P.priced[t] & ~np.isnan(P.ni[t])


def select(P, t, variant):
    """Return (held mask over all tickers, eligible index array sorted by ticker)."""
    elig = eligible_mask(P, t)
    idx = np.where(elig)[0]                     # tickers are sorted, so idx is ticker order
    held = np.zeros(P.N, bool)
    if variant in ('P0', 'P3', 'P4'):
        s = P.ni[t, idx]
        cut = np.percentile(s, 80)
        held[idx[s < cut]] = True
    elif variant == 'P1':
        s = P.ni[t, idx]
        cut = np.percentile(s, 90)
        held[idx[s < cut]] = True
    elif variant == 'P2':
        s = P.ni[t, idx]
        held[idx[s < 0]] = True
    elif variant == 'P5':
        e5 = P.member[t] & P.priced[t] & ~np.isnan(P.ni24[t])
        j = np.where(e5)[0]
        s = P.ni24[t, j]
        cut = np.percentile(s, 80)
        held[j[s < cut]] = True
    return held, idx


def p0_exclusions(P):
    out = []
    for t in range(P.T):
        held, idx = select(P, t, 'P0')
        out.append(np.array([i for i in idx if not held[i]], dtype=int))
    return out


# ----------------------------------------------------------------------------- Addendum C draws
def control_draws(P, k_by_month):
    """Addendum C: one default_rng(CONTROL_SEED) for the whole run, months in calendar order,
    draws 1..N_DRAWS in sequence within each month."""
    rng = np.random.default_rng(CONTROL_SEED)
    draws = []
    for t in range(P.T):
        idx = np.where(eligible_mask(P, t))[0]
        k = int(k_by_month[t])
        month = []
        for _ in range(N_DRAWS):
            month.append(np.sort(rng.choice(idx, size=k, replace=False)))
        draws.append(month)
    return draws


def save_draws(P, draws, path):
    tk = np.array(P.tickers)
    with gzip.GzipFile(path, 'wb', mtime=0) as raw, io.TextIOWrapper(raw, newline='') as f:
        f.write('month,reb_date,draw,excluded\n')
        for t in range(P.T):
            for j, ex in enumerate(draws[t], start=1):
                f.write(f"{P.months[t]},{P.reb[t]},{j},{' '.join(tk[ex])}\n")
    # hash the uncompressed content so the hash does not depend on gzip metadata
    h = hashlib.sha256(gzip.open(path, 'rb').read()).hexdigest()
    with open(path + '.sha256', 'w') as g:
        g.write(f'{h}  control_draws.csv (uncompressed content of control_draws.csv.gz)\n')
    return h


# ----------------------------------------------------------------------------- simulation
def is_quarter_reb(reb_date):
    return pd.Timestamp(reb_date).month in (3, 6, 9, 12)


def simulate(P, targets, cost, quarterly=False):
    """targets: list (len T) of arrays (P, N) of unnormalised target weights at each rebalance
    (0 = not held). Rows are portfolios (1 for a strategy, N_DRAWS for the control).
    Returns net monthly returns (T, P), turnover (T, P)."""
    Pn = targets[0].shape[0]
    v = np.zeros((Pn, P.N))          # drifted dollar values, book starts as cash = 1
    cash_start = np.ones(Pn)
    out = np.zeros((P.T, Pn)); turn = np.zeros((P.T, Pn))
    for t in range(P.T):
        V0 = v.sum(axis=1) if t > 0 else cash_start
        rebal = (t == 0) or (not quarterly) or is_quarter_reb(P.reb[t])
        if rebal:
            tw = targets[t].astype(float).copy()
            s = tw.sum(axis=1, keepdims=True)
            tgt = np.where(s > 0, tw / np.where(s > 0, s, 1), 0) * V0[:, None]
        else:
            tgt = v.copy()
        traded = np.abs(tgt - v).sum(axis=1)
        # names that stop trading during the holding month
        r = P.ret[t]; dead = np.isnan(r)
        alive_val = np.where(dead[None, :], 0.0, tgt)
        dead_val = np.where(dead[None, :], tgt, 0.0)
        proceeds = (dead_val * (1 + np.nan_to_num(P.exitret[t]))[None, :]).sum(axis=1)
        traded_exit = dead_val.sum(axis=1) + proceeds     # sale at last close + reinvestment
        asum = alive_val.sum(axis=1)
        scale = np.where(asum > 0, (asum + proceeds) / np.where(asum > 0, asum, 1), 1)
        start = alive_val * scale[:, None]
        end = start * (1 + np.nan_to_num(r))[None, :]
        gross_end = end.sum(axis=1)
        c_amt = cost * (traded + traded_exit)
        net_end = gross_end - c_amt
        out[t] = net_end / V0 - 1
        turn[t] = (traded + traded_exit) / V0
        v = end * np.where(gross_end > 0, net_end / np.where(gross_end > 0, gross_end, 1), 1)[:, None]
    return out, turn


def strategy_targets(P, variant):
    rows = []
    ew = variant == 'P4'
    for t in range(P.T):
        held, _ = select(P, t, variant)
        w = np.where(held, 1.0 if ew else P.mcap[t], 0.0)
        rows.append(w)
    return np.array(rows)[None, :, :].transpose(1, 0, 2)   # list over t of (1, N)


def control_targets(P, draws):
    out = []
    for t in range(P.T):
        elig = eligible_mask(P, t)
        M = np.tile(np.where(elig, P.mcap[t], 0.0), (N_DRAWS, 1))
        for j in range(N_DRAWS):
            M[j, draws[t][j]] = 0.0
        out.append(M)
    return out


def universe_targets(P):
    return [np.where(eligible_mask(P, t), P.mcap[t], 0.0)[None, :] for t in range(P.T)]


# ----------------------------------------------------------------------------- coverage / bound
def coverage(P):
    rows = []
    for t in range(P.T):
        m = int(P.member[t].sum())
        e = int(eligible_mask(P, t).sum())
        rows.append(dict(month=P.months[t], reb=P.reb[t], members=m, priced=int((P.member[t] & P.priced[t]).sum()),
                         eligible=e, coverage=e / m if m else np.nan))
    return pd.DataFrame(rows)


def bound_adjust(P, rets, cost, cov):
    """Low-vol bounded rule (low-vol PREREG Addendum B.2) for any month with coverage < 90%:
    add 20% of the ineligible members, each at the average weight of the portfolio's held names, each
    earning that month's worst eligible-member return, paying a round trip of costs.
    rets: (T, P) net monthly returns -> bounded (T, P)."""
    out = rets.copy()
    for t in range(P.T):
        if cov.coverage.iloc[t] < 0.90:
            held, idx = select(P, t, 'P0')
            n = int(held.sum())
            inelig = int(P.member[t].sum()) - len(idx)
            added = 0.2 * inelig
            worst = float(np.nanmin(P.ret[t, idx])) if len(idx) else 0.0
            sleeve = worst - 2 * cost
            out[t] = (n * rets[t] + added * sleeve) / (n + added)
    return out


# ----------------------------------------------------------------------------- stats
def win(P, a, b):
    return np.array([a <= m <= b for m in P.months])


def stats(P, r, mask):
    r = np.asarray(r)[mask]; rf = P.rf[mask]
    n = len(r)
    ex = r - rf
    return dict(months=int(n), cagr=float(np.prod(1 + r) ** (12.0 / n) - 1),
                sharpe=float(ex.mean() / ex.std(ddof=1) * np.sqrt(12)), vol=float(r.std(ddof=1) * np.sqrt(12)))


def quarter_label(m):
    y, mm = m.split('-'); return f"{y}Q{(int(mm) - 1) // 3 + 1}"


def spy_checks(P, p0, spy, a, b):
    mask = win(P, a, b)
    s0 = stats(P, p0, mask); ss = stats(P, spy, mask)
    return dict(p0=s0, spy=ss, cagr_ok=bool(s0['cagr'] >= ss['cagr'] - 0.01), sharpe_ok=bool(s0['sharpe'] >= ss['sharpe']))


def block_bootstrap_ci(P, p0, spy, mask, block=6, reps=2000, seed=7):
    rng = np.random.default_rng(seed)
    a = p0[mask]; b = spy[mask]; rf = P.rf[mask]; n = len(a)
    ds, dc = [], []
    nb = int(np.ceil(n / block))
    for _ in range(reps):
        st = rng.integers(0, n, nb)
        ix = np.concatenate([(np.arange(s, s + block) % n) for s in st])[:n]
        x, y, f = a[ix], b[ix], rf[ix]
        sh = lambda z: (z - f).mean() / (z - f).std(ddof=1) * np.sqrt(12)
        ds.append(sh(x) - sh(y))
        dc.append(np.prod(1 + x) ** (12 / n) - np.prod(1 + y) ** (12 / n))
    q = lambda z: [float(np.percentile(z, 2.5)), float(np.percentile(z, 97.5))]
    return dict(sharpe_diff_ci95=q(ds), excess_cagr_ci95=q(dc))


def deflated_sharpe(P, r, mask, n_trials):
    from math import erf, sqrt, log
    x = r[mask] - P.rf[mask]; n = len(x)
    sr = x.mean() / x.std(ddof=1)
    sk = float(pd.Series(x).skew()); ku = float(pd.Series(x).kurt()) + 3
    # expected max Sharpe of n_trials under the null (variance of SR estimates ~ 1/n)
    e = 0.5772156649
    z1 = np.sqrt(2 * log(max(n_trials, 2)))
    sr0 = (1 / sqrt(n)) * ((1 - e) * z1 + e * z1)  # rough approximation
    denom = sqrt(max(1e-12, 1 - sk * sr + (ku - 1) / 4 * sr ** 2))
    z = (sr - sr0) * sqrt(n - 1) / denom
    return float(0.5 * (1 + erf(z / sqrt(2))))


# ----------------------------------------------------------------------------- pipeline
def run(P, outdir, synthetic=True):
    os.makedirs(outdir, exist_ok=True)
    tagmark = 'SYNTHETIC — NOT REAL RESULTS — ' if synthetic else ''
    cov = coverage(P)
    cov.to_csv(os.path.join(outdir, 'coverage_monthly.csv'), index=False)
    # P0 exclusions and the Addendum C control stream (drawn once, before any performance number)
    excl = p0_exclusions(P)
    draws = control_draws(P, [len(e) for e in excl])
    dpath = os.path.join(outdir, 'control_draws.csv.gz')
    dhash = save_draws(P, draws, dpath)

    strat = {v: strategy_targets(P, v) for v in VARIANTS}
    ctrl = control_targets(P, draws)
    univ = universe_targets(P)
    R = {}
    for c in COSTS:
        R[c] = {}
        for v in VARIANTS:
            r, to = simulate(P, strat[v], c, quarterly=(v == 'P3'))
            R[c][v] = r[:, 0]
            R[c][v + '_turn'] = to[:, 0]
        rc, _ = simulate(P, ctrl, c)
        R[c]['CTRL'] = rc
        rcq, _ = simulate(P, ctrl, c, quarterly=True)
        R[c]['CTRLQ'] = rcq
        ru, _ = simulate(P, univ, c)
        R[c]['UNIV'] = ru[:, 0]
        R[c]['SPY'] = P.spy - 0.0
    # SPY cost: initial buy only
    for c in COSTS:
        s = R[c]['SPY'].copy(); s[0] = (1 + s[0]) * (1 - c) - 1; R[c]['SPY'] = s

    # bounded versions (only months with coverage < 90% change)
    B = {}
    for c in COSTS:
        B[c] = {k: bound_adjust(P, R[c][k][:, None] if R[c][k].ndim == 1 else R[c][k], c, cov)
                for k in VARIANTS + ['CTRL', 'CTRLQ', 'UNIV']}
        B[c] = {k: (v[:, 0] if v.shape[1] == 1 else v) for k, v in B[c].items()}
    bounded_months = [m for m, cv in zip(P.months, cov.coverage) if cv < 0.90]
    use_bound = len(bounded_months) > 0

    def series(c, k):
        if use_bound and k in B[c]:
            return B[c][k]
        return R[c][k]

    def control_eval(c, window, p0key='P0', ctrlkey='CTRL'):
        mask = win(P, *window)
        p0 = series(c, p0key); C = series(c, ctrlkey)
        s0 = stats(P, p0, mask)
        cs = [stats(P, C[:, j], mask) for j in range(C.shape[1])]
        cc = np.array([x['cagr'] for x in cs]); ch = np.array([x['sharpe'] for x in cs])
        pct_c = 100.0 * np.mean(cc < s0['cagr']); pct_s = 100.0 * np.mean(ch < s0['sharpe'])
        return dict(p0=s0, ctrl_median_cagr=float(np.median(cc)), ctrl_median_sharpe=float(np.median(ch)),
                    ctrl_p95_cagr=float(np.percentile(cc, 95)), ctrl_p95_sharpe=float(np.percentile(ch, 95)),
                    pct_cagr=float(pct_c), pct_sharpe=float(pct_s),
                    above95=bool(s0['cagr'] > np.percentile(cc, 95) and s0['sharpe'] > np.percentile(ch, 95)),
                    net_excess_vs_median=float(s0['cagr'] - np.median(cc)),
                    ctrl_cagr_draws=cc, ctrl_sharpe_draws=ch)

    dev_mask = win(P, *DEV)
    # ---- dev screen (0.10%/side)
    dv = control_eval(VC, DEV)
    dsp = spy_checks(P, series(VC, 'P0'), R[VC]['SPY'], *DEV)
    dev_checks = {
        'sec3_cagr_ge_spy_minus_1pt': dsp['cagr_ok'],
        'sec3_sharpe_ge_spy': dsp['sharpe_ok'],
        'addA3_net_excess_vs_random_median_pos': bool(dv['net_excess_vs_median'] > 0),
    }
    dev_pass = all(dev_checks.values())
    # MDE from realized dev P0 returns (Addendum B.4), reported before judging
    p0d = series(VC, 'P0')[dev_mask]; spd = R[VC]['SPY'][dev_mask]
    te = float(np.std(p0d - spd, ddof=1) * np.sqrt(12))
    disp = float(np.std(dv['ctrl_cagr_draws'], ddof=1))
    mde = dict(dev_TE_vs_spy=te, mde_vs_spy_test=2.80 * te / np.sqrt(71 / 12), mde_vs_spy_dev=2.80 * te / np.sqrt(5),
               ctrl_dispersion_dev=disp, mde_vs_ctrl_test=2.80 * disp / np.sqrt(71 / 12))

    result = dict(label=P.label, draws_sha256=dhash, bounded_months=bounded_months, dev_checks=dev_checks,
                  dev_pass=dev_pass, mde=mde)
    lines = []
    verdict = 'FAIL'
    stage = 'dev'
    if not dev_pass:
        pct_c, pct_s, nex = dv['pct_cagr'], dv['pct_sharpe'], dv['net_excess_vs_median']
        verdict = 'FAIL'
        head_win = 'dev 2016-01..2020-12; stopped at dev, test not run'
    else:
        stage = 'test'
        tv = control_eval(VC, TEST)
        tsp = spy_checks(P, series(VC, 'P0'), R[VC]['SPY'], *TEST)
        # quarters
        tmask = win(P, *TEST)
        q = {}
        for m, a, b in zip(np.array(P.months)[tmask], series(VC, 'P0')[tmask], R[VC]['SPY'][tmask]):
            q.setdefault(quarter_label(m), [1.0, 1.0])
            q[quarter_label(m)][0] *= 1 + a; q[quarter_label(m)][1] *= 1 + b
        qex = {k: v[0] - v[1] for k, v in q.items()}
        q_ok_n = sum(1 for x in qex.values() if x >= -0.0025)
        h1 = spy_checks(P, series(VC, 'P0'), R[VC]['SPY'], *HALF1)
        h2 = spy_checks(P, series(VC, 'P0'), R[VC]['SPY'], *HALF2)
        rec = spy_checks(P, series(VC, 'P0'), R[VC]['SPY'], *RECENT)
        tchecks = {
            'months_ge_60': bool(tv['p0']['months'] >= 60),
            'primary_above_95th_pct_random_cagr_and_sharpe': tv['above95'],
            'addA3_net_excess_vs_random_median_pos': bool(tv['net_excess_vs_median'] > 0),
            'sec_spy_cagr_ge_spy_minus_1pt': tsp['cagr_ok'],
            'sec_spy_sharpe_ge_spy': tsp['sharpe_ok'],
            'sec_most_quarters_excess_ge_-0.25pt': bool(q_ok_n > len(qex) / 2),
            'sec_recent_jul2025_nov2026_cagr': rec['cagr_ok'],
            'sec_half1_spy': bool(h1['cagr_ok'] and h1['sharpe_ok']),
            'sec_half2_spy': bool(h2['cagr_ok'] and h2['sharpe_ok']),
        }
        verdict = 'PASS' if all(tchecks.values()) else 'FAIL'
        pct_c, pct_s, nex = tv['pct_cagr'], tv['pct_sharpe'], tv['net_excess_vs_median']
        head_win = 'test 2021-01..2026-11'
        result.update(test_checks=tchecks, quarters_ok=f'{q_ok_n}/{len(qex)}', quarter_excess=qex,
                      halves=dict(h1=h1, h2=h2), recent=rec, test_spy=tsp,
                      bootstrap=block_bootstrap_ci(P, series(VC, 'P0'), R[VC]['SPY'], tmask),
                      dsr=deflated_sharpe(P, series(VC, 'P0'), tmask, n_trials=6))
        result['test_control'] = {k: v for k, v in tv.items() if not k.endswith('_draws')}

    # ---- header
    lines.append(f"{tagmark}Random-control percentile ({head_win}, 0.10%/side): CAGR {pct_c:.1f}, Sharpe {pct_s:.1f} | "
                 f"P0 net excess over random-control median at 0.10%/side: {nex * 100:+.2f}%/yr | {verdict}")
    def covwin(a, b):
        m = win(P, a, b); return cov.coverage[m].min(), cov.coverage[m].mean()
    dmin, davg = covwin(*DEV); tmin, tavg = covwin(*TEST); rmin, _ = covwin(*RECENT)
    lines.append(f"{tagmark}Coverage (Addendum B same-source recount, eligible = price and NI / members): "
                 f"dev min {dmin * 100:.1f}% (avg {davg * 100:.1f}%), test min {tmin * 100:.1f}% (avg {tavg * 100:.1f}%), "
                 f"Jul 2025-Nov 2026 min {rmin * 100:.1f}%; months <90%: {len(bounded_months)}"
                 f"{' (' + ', '.join(bounded_months) + '); low-vol bounded rule applied, verdict uses bounded returns' if bounded_months else '; no loser bound needed'}")
    # ---- secondary SPY
    w = DEV if stage == 'dev' else TEST
    sp = spy_checks(P, series(VC, 'P0'), R[VC]['SPY'], *w)
    lines.append(f"{tagmark}Secondary, UNDERPOWERED (vs SPY, {w[0]}..{w[1]}, 0.10%/side): P0 CAGR {sp['p0']['cagr'] * 100:.2f}% vs "
                 f"SPY {sp['spy']['cagr'] * 100:.2f}%; P0 Sharpe {sp['p0']['sharpe']:.2f} vs SPY {sp['spy']['sharpe']:.2f}")
    lines.append('')
    lines.append(f"Data: {P.label}")
    lines.append(f"Control draws: {N_DRAWS}, seed {CONTROL_SEED} (Addendum C), SHA-256 of draws file {dhash}")
    lines.append(f"Verdict basis: {'bounded' if use_bound else 'raw'} returns. Dev checks: " +
                 ', '.join(f"{k}={'ok' if v else 'FAIL'}" for k, v in dev_checks.items()))
    if stage == 'test':
        lines.append('Test checks: ' + ', '.join(f"{k}={'ok' if v else 'FAIL'}" for k, v in result['test_checks'].items()) +
                     f"; quarters ok {result['quarters_ok']}")
        bs = result['bootstrap']
        lines.append(f"6-month block bootstrap 95% CI: Sharpe diff {bs['sharpe_diff_ci95'][0]:+.2f}..{bs['sharpe_diff_ci95'][1]:+.2f}; "
                     f"excess CAGR {bs['excess_cagr_ci95'][0] * 100:+.2f}..{bs['excess_cagr_ci95'][1] * 100:+.2f}%/yr; DSR {result['dsr']:.3f}")
    else:
        lines.append('Test 2021-01..2026-11 not run (dev stop, Addendum A.2: closed, no re-cuts).')
    lines.append(f"MDE (recomputed from dev): TE vs SPY {te * 100:.2f}%/yr; MDE vs SPY test {mde['mde_vs_spy_test'] * 100:.2f}%/yr; "
                 f"random-control dispersion {disp * 100:.2f}%/yr; MDE vs control test {mde['mde_vs_ctrl_test'] * 100:.2f}%/yr")
    # ---- tables: all variants, all costs, dev (and test if run), raw
    rows = []
    windows = [('dev', DEV)] + ([('test', TEST)] if stage == 'test' else [])
    for wn, wdw in windows:
        mask = win(P, *wdw)
        for c in COSTS:
            for v in VARIANTS + ['UNIV']:
                s = stats(P, R[c][v], mask)
                rows.append(dict(window=wn, cost=c, series=v, basis='raw', **s,
                                 avg_monthly_turnover=float(np.mean(R[c][v + '_turn'][mask])) if v in VARIANTS else np.nan))
            s = stats(P, R[c]['SPY'], mask); rows.append(dict(window=wn, cost=c, series='SPY', basis='raw', **s))
            for ck, pk in (('CTRL', 'P0'), ('CTRLQ', 'P3')):
                ce = control_eval(c, wdw, pk, ck)
                rows.append(dict(window=wn, cost=c, series=f'{ck}_median', basis='bounded' if use_bound else 'raw',
                                 months=int(mask.sum()), cagr=ce['ctrl_median_cagr'], sharpe=ce['ctrl_median_sharpe']))
                rows.append(dict(window=wn, cost=c, series=f'{pk}_vs_{ck}', basis='bounded' if use_bound else 'raw',
                                 pct_cagr=ce['pct_cagr'], pct_sharpe=ce['pct_sharpe'],
                                 net_excess_vs_median=ce['net_excess_vs_median']))
            if use_bound:
                s = stats(P, B[c]['P0'], mask); rows.append(dict(window=wn, cost=c, series='P0', basis='bounded', **s))
    tab = pd.DataFrame(rows)
    tab.to_csv(os.path.join(outdir, 'results_table.csv'), index=False)
    lines.append('')
    lines.append('All variants (logged, only P0 can pass), raw, CAGR %/yr / Sharpe:')
    for wn, _ in windows:
        for c in COSTS:
            sub = tab[(tab.window == wn) & (tab.cost == c) & (tab.basis == 'raw') & tab.series.isin(VARIANTS + ['UNIV', 'SPY'])]
            lines.append(f"  {wn} {c * 100:.2f}%/side: " + '; '.join(
                f"{r.series} {r.cagr * 100:.2f}/{r.sharpe:.2f}" for r in sub.itertuples()))
    lines.append('')
    lines.append('Random-control comparison by window and cost (pct CAGR / pct Sharpe / net excess vs median %/yr):')
    for r in tab[tab.series.isin(['P0_vs_CTRL', 'P3_vs_CTRLQ'])].itertuples():
        lines.append(f"  {r.window} {r.cost * 100:.2f}%/side {r.series} [{r.basis}]: {r.pct_cagr:.1f} / {r.pct_sharpe:.1f} / "
                     f"{r.net_excess_vs_median * 100:+.2f}")
    cov_y = cov.assign(year=cov.month.str[:4]).groupby('year').coverage.agg(['mean', 'min'])
    lines.append('')
    lines.append('Coverage by year (mean / min %): ' + '; '.join(
        f"{y} {a * 100:.1f}/{b * 100:.1f}" for y, (a, b) in cov_y.iterrows()))
    report = '\n'.join(lines) + '\n'
    open(os.path.join(outdir, 'REPORT.txt'), 'w').write(report)
    result.update(verdict=verdict, stage=stage, header=lines[:3])
    json.dump(result, open(os.path.join(outdir, 'summary.json'), 'w'), indent=1, default=lambda o: o.item() if hasattr(o, 'item') else str(o))
    return report


# ----------------------------------------------------------------------------- real data (not run before Dec 26)
def build_real_panel():
    raise NotImplementedError('Real panel builder is added and run only for the Dec 26 run.')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--synthetic', action='store_true')
    ap.add_argument('--edge', choices=['planted', 'none'], default='none')
    ap.add_argument('--seed', type=int, default=20261221)
    ap.add_argument('--tag', default=None)
    ap.add_argument('mode', nargs='?', default=None)
    a = ap.parse_args()
    if a.synthetic:
        P = make_synthetic(a.edge, a.seed)
        tag = a.tag or a.edge
        out = os.path.join(SCRATCH, f'synthetic_{tag}')
        print(run(P, out, synthetic=True))
    elif a.mode == 'real':
        P = build_real_panel()
        print(run(P, os.path.join(HERE, 'results'), synthetic=False))
    else:
        ap.print_help()


if __name__ == '__main__':
    main()
