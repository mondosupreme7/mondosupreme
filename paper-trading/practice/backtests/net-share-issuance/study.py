#!/usr/bin/env python3
"""Net share issuance study. PAPER ONLY, simulated money, not advice.

Pre-registration: PREREG.md (committed first, before any result), with Addenda A, B, C and D.
Addendum A: the PRIMARY test is the random same-size exclusion control; SPY comparisons are
secondary, labeled UNDERPOWERED, and still required. Addendum C fixes the random-control stream.

Usage (real pipeline only; the synthetic harness lives in tests/test_synthetic.py):
  python3 study.py backfill       -> Addendum B.3 acceptance-timestamp backfill from the EDGAR filing index
  python3 study.py --panel-only   -> build the point-in-time panel and the Addendum B coverage recount; no returns
  python3 study.py real           -> the real run (Dec 26): dev screen first, test only if dev passes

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
import sys, os, io, json, glob, gzip, hashlib, argparse, collections, datetime, pickle
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
SCRATCH = os.path.join(HERE, 'scratch')
CONTROL_SEED = 20261226
N_DRAWS = 1000
COSTS = [0.0005, 0.0010, 0.0015]
VC = 0.0010
# Windows are labeled by REBALANCE month (Addendum E). Each rebalance month-end holds until the next
# month-end, so holding months are one month later than these labels.
#   dev    = rebalances 2016-01-29..2020-12-31 (holdings Feb 2016-Jan 2021, 60)
#   test   = rebalances 2021-01-29..2026-10-30 (holdings Feb 2021-Nov 2026, 70)
#   halves = rebalances 2021-01..2023-12 and 2024-01..2026-10
#   recent = rebalances 2025-06..2026-10 (holdings Jul 2025-Nov 2026, 17)
# The 2015-12-31 rebalance is not in any window and is not held; the 2026-11-30 rebalance is not scored.
WINDOW_LABEL = 'rebalance_month'
DEV = ('2016-01', '2020-12')
TEST = ('2021-01', '2026-10')
HALF1 = ('2021-01', '2023-12')
HALF2 = ('2024-01', '2026-10')
RECENT = ('2025-06', '2026-10')
FIRST_REB_MONTH = '2016-01'
LAST_REB_MONTH = '2026-10'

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
    if getattr(P, 'entry_i', None) is not None:
        return simulate_daily(P, targets, cost, quarterly)
    return simulate_monthly(P, targets, cost, quarterly)


def simulate_monthly(P, targets, cost, quarterly=False):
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
    earning that month's worst eligible-member return minus a 0.20% round-trip cost (Addendum D.2).
    rets: (T, P) net monthly returns -> bounded (T, P)."""
    out = rets.copy()
    for t in range(P.T):
        if cov.coverage.iloc[t] < 0.90:
            held, idx = select(P, t, 'P0')
            n = int(held.sum())
            inelig = int(P.member[t].sum()) - len(idx)
            added = 0.2 * inelig
            worst = float(np.nanmin(P.ret[t, idx])) if len(idx) else 0.0
            sleeve = worst - 0.0020
            out[t] = (n * rets[t] + added * sleeve) / (n + added)
    return out


# ----------------------------------------------------------------------------- stats
def reb_months(P):
    return [str(r)[:7] for r in P.reb]


def win(P, a, b):
    """Rows whose rebalance month is in [a, b] (Addendum E: windows are labeled by rebalance date)."""
    return np.array([a <= m <= b for m in reb_months(P)])


def scored_rows(P):
    """Rows inside any scored window: rebalances FIRST_REB_MONTH..LAST_REB_MONTH (Addendum E.1-E.2)."""
    return win(P, FIRST_REB_MONTH, LAST_REB_MONTH)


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
    bounded_months = [m for m, cv, sc in zip(reb_months(P), cov.coverage, scored_rows(P)) if cv < 0.90 and sc]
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

    touched = dict(dev=int(sum(1 for m in bounded_months if DEV[0] <= m <= DEV[1])),
                  test=int(sum(1 for m in bounded_months if TEST[0] <= m <= TEST[1])))
    result = dict(label=P.label, draws_sha256=dhash, bounded_months=bounded_months, bounded_rule_months_touched=touched, dev_checks=dev_checks,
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
                 f"{' (' + ', '.join(bounded_months) + '); low-vol bounded rule applied, verdict uses bounded returns' if bounded_months else '; no loser bound needed'}"
                 f"; bounded rule months touched: dev {touched['dev']}, test {touched['test']}")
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
    cov_y = cov.assign(year=[m[:4] for m in reb_months(P)], scored=scored_rows(P))
    cov_y = cov_y[cov_y.scored].groupby('year').coverage.agg(['mean', 'min'])
    lines.append('')
    lines.append('Coverage by rebalance year, scored windows (mean / min %): ' + '; '.join(
        f"{y} {a * 100:.1f}/{b * 100:.1f}" for y, (a, b) in cov_y.iterrows()))
    report = '\n'.join(lines) + '\n'
    open(os.path.join(outdir, 'REPORT.txt'), 'w').write(report)
    result.update(verdict=verdict, stage=stage, header=lines[:3])
    json.dump(result, open(os.path.join(outdir, 'summary.json'), 'w'), indent=1, default=lambda o: o.item() if hasattr(o, 'item') else str(o))
    return report




# ----------------------------------------------------------------------------- holding-period returns (real path)
IRX_FILE = '/workspace/backtest-rigor/data/%5EIRX.json'
SIP_ALL_DIR = '/workspace/lowvol/data/sip_all'
SIP_BACKFILL_ALL = '/workspace/stock-trader/breadth-count/alpaca_missing/all.json'


def load_total_return_bars():
    """Alpaca SIP daily bars, adjustment=all (splits + dividends), for returns (PREREG section 8).
    Returns dict ticker -> DataFrame(open, close) indexed by date. Yahoo is not used for returns."""
    bars = {}
    for f in sorted(glob.glob(os.path.join(SIP_ALL_DIR, '*.json'))):
        bars.update(json.load(open(f)))
    for k, v in json.load(open(SIP_BACKFILL_ALL)).items():
        bars.setdefault(k, v)
    out = {}
    for k, v in bars.items():
        df = pd.DataFrame(v, columns=['d', 'o', 'h', 'l', 'c', 'v']).drop_duplicates('d').set_index('d')
        df.index = pd.to_datetime(df.index)
        out[k.replace('.', '-')] = pd.DataFrame({'open': df['o'].astype(float), 'close': df['c'].astype(float)})
    return out


def load_rf_daily(cal):
    """3-month T-bill (^IRX, Yahoo) daily rate = yield/100/252, as in the low-vol study."""
    r = json.load(open(IRX_FILE))['chart']['result'][0]
    s = pd.Series(r['indicators']['quote'][0]['close'],
                  index=pd.to_datetime([datetime.datetime.fromtimestamp(t, datetime.timezone.utc).date()
                                        for t in r['timestamp']]), dtype=float)
    s = s[~s.index.duplicated()].sort_index()
    return s.reindex(cal).ffill().bfill().values / 100.0 / 252.0


def attach_holding_returns(P, bars=None, rf_daily=None):
    """Attach daily total-return opens/closes, the entry/exit session of every rebalance row, the
    per-name holding returns used by the bounded rule, SPY and T-bills.

    Timing (PREREG section 4): rebalance at the close of d, trade at the open of the next session.
    Row k holds from the open of session entry[k] (first session after reb[k]) to the open of
    entry[k+1]; the last row exits at the open of the first session after the month-end following its
    rebalance. Names that stop trading are handled day by day in simulate_daily (Addendum D.5).
    Per-name ret[k, i] = exit open / entry open - 1 if the name trades at the exit open; otherwise NaN
    and exitret[k, i] = last available close after entry / entry open - 1.
    """
    if bars is None:
        bars = load_total_return_bars()
    spy = bars['SPY']
    cal = spy.index
    N = P.N
    OP = np.full((len(cal), N), np.nan); CL = np.full((len(cal), N), np.nan)
    for i, t in enumerate(P.tickers):
        b = bars.get(t)
        if b is None:
            continue
        OP[:, i] = b['open'].reindex(cal).values
        CL[:, i] = b['close'].reindex(cal).values
    reb = [pd.Timestamp(x) for x in P.reb]
    entry = []
    for d in reb:
        k = int(np.searchsorted(cal.values, np.datetime64(d), side='right'))
        entry.append(k)
    exit_ = []
    for k in range(len(reb)):
        if k + 1 < len(reb):
            exit_.append(entry[k + 1])
        else:
            nxt_me = (reb[k] + pd.offsets.MonthBegin(1)) + pd.offsets.MonthEnd(0)
            exit_.append(int(np.searchsorted(cal.values, np.datetime64(nxt_me), side='right')))
    T = P.T
    ret = np.full((T, N), np.nan); exitret = np.full((T, N), np.nan)
    for k in range(T):
        e, x = entry[k], exit_[k]
        if e >= len(cal) or x >= len(cal):
            raise RuntimeError(f'holding period for rebalance {P.reb[k]} is not complete in the price data')
        o0 = OP[e]; o1 = OP[x]
        ok = np.isfinite(o0) & (o0 > 0)
        full = ok & np.isfinite(o1) & (o1 > 0)
        ret[k, full] = o1[full] / o0[full] - 1
        for i in np.where(ok & ~full)[0]:
            seg = CL[e:x, i]
            seg = seg[np.isfinite(seg)]
            last = seg[-1] if len(seg) else o0[i]
            exitret[k, i] = last / o0[i] - 1
        # names with no entry open: cannot be bought at the entry; ret stays NaN, exitret 0 (never eligible
        # unless priced on d, which is checked separately)
        exitret[k, ~ok & np.isnan(exitret[k])] = 0.0
    spy_o = spy['open'].values
    spy_ret = np.array([spy_o[exit_[k]] / spy_o[entry[k]] - 1 for k in range(T)])
    rfd = load_rf_daily(cal) if rf_daily is None else rf_daily
    rf = np.array([float(np.prod(1 + rfd[entry[k]:exit_[k]]) - 1) for k in range(T)])
    P.ret, P.exitret, P.spy, P.rf = ret, exitret, spy_ret, rf
    P.daily_open, P.daily_close = OP, CL
    P.spy_open = spy_o
    P.entry_i, P.exit_i = np.array(entry), np.array(exit_)
    P.label = 'REAL point-in-time panel'
    return P


def simulate_daily(P, targets, cost, quarterly=False):
    """Daily-path simulation for the real panel (needs attach_holding_returns).
    - At the entry open of a rebalance row the book is reset to target weights. Cost = cost x traded
      notional, traded notional = sum |target - drifted value| (buys and sells), including the initial
      buy from cash. Between quarterly rebalances P3 keeps its drifted book.
    - Positions grow with total-return prices session by session.
    - A held name that stops trading (no bar from some session on, through the exit open) is sold at its
      last available close. The proceeds are spread pro rata over the remaining holdings at their
      drifted values at that close (Addendum D.5) and ride with them until the next rebalance. Cost is
      charged on the sale and on the reinvestment. If nothing remains, proceeds sit in cash and are
      invested at the next rebalance.
    Returns net monthly returns (T, Pn), turnover (T, Pn)."""
    Pn = targets[0].shape[0]
    N = P.N
    OP, CL = P.daily_open, P.daily_close
    sh = np.zeros((Pn, N))
    cash = np.ones(Pn)
    out = np.zeros((P.T, Pn)); turn = np.zeros((P.T, Pn))

    def spread(values, proceeds):
        tot = values.sum(axis=1)
        ok = tot > 0
        add = np.where(ok[:, None], values / np.where(ok[:, None], tot[:, None], 1) * proceeds[:, None], 0.0)
        left = np.where(ok, 0.0, proceeds)
        return add, left

    def sell_stuck(sh, cash, tradable, price, lastc):
        stuck = (sh > 0) & ~tradable[None, :]
        traded = np.zeros(Pn)
        if stuck.any():
            dead_val = np.where(stuck, sh * np.nan_to_num(lastc)[None, :], 0.0)
            proceeds = dead_val.sum(axis=1)
            sh = np.where(stuck, 0.0, sh)
            cur = np.where(tradable[None, :], sh * np.nan_to_num(price)[None, :], 0.0)
            add, left = spread(cur, proceeds)
            cur = cur + add
            cash = cash + left
            Vnow = cur.sum(axis=1) + cash
            c_amt = cost * (dead_val.sum(axis=1) + proceeds)
            scale = np.where(Vnow > 0, (Vnow - c_amt) / np.where(Vnow > 0, Vnow, 1), 1)
            cur = cur * scale[:, None]; cash = cash * scale
            sh = np.where(tradable[None, :], cur / np.where(tradable, price, 1)[None, :], 0.0)
            traded = dead_val.sum(axis=1) + proceeds
        return sh, cash, traded

    def last_close_before(e):
        lastc = np.full(N, np.nan)
        for i in range(N):
            seg = CL[:e, i]
            seg = seg[np.isfinite(seg)]
            if len(seg):
                lastc[i] = seg[-1]
        return lastc

    for t in range(P.T):
        e, x = int(P.entry_i[t]), int(P.exit_i[t])
        o_e = OP[e]
        tradable = np.isfinite(o_e) & (o_e > 0)
        traded = np.zeros(Pn)
        sh, cash, tr = sell_stuck(sh, cash, tradable, o_e, last_close_before(e))
        traded += tr
        val = np.where(tradable[None, :], sh * np.nan_to_num(o_e)[None, :], 0.0)
        V0 = val.sum(axis=1) + cash
        rebal = (t == 0) or (not quarterly) or is_quarter_reb(P.reb[t])
        if rebal:
            tw = np.where(tradable[None, :], targets[t].astype(float), 0.0)
            ssum = tw.sum(axis=1, keepdims=True)
            tgt_w = np.where(ssum > 0, tw / np.where(ssum > 0, ssum, 1), 0)
            vs = val.sum(axis=1, keepdims=True)
            cur_w = val + np.where(vs > 0, val / np.where(vs > 0, vs, 1) * cash[:, None], 0)
            tn = np.abs(tgt_w * V0[:, None] - cur_w).sum(axis=1)
            traded += tn
            Vinv = V0 - cost * tn
            tgt = tgt_w * Vinv[:, None]
            sh = np.where(tradable[None, :], tgt / np.where(tradable, o_e, 1)[None, :], 0.0)
            cash = np.zeros(Pn)
        elif np.any(cash > 1e-15):
            add, left = spread(val, cash)
            traded += 2 * cash
            newval = val + add
            sh = np.where(tradable[None, :], newval / np.where(tradable, o_e, 1)[None, :], 0.0)
            cash = left
        last_close = np.tile(np.where(tradable, o_e, np.nan), (Pn, 1))
        last_sess = np.full(N, e - 1)          # session of each name's latest close since entry (e-1 = entry open)
        for s_ in range(e, x):
            c = CL[s_]
            has = np.isfinite(c)
            held = sh > 0
            last_close = np.where(has[None, :] & held, np.broadcast_to(c, (Pn, N)), last_close)
            last_idx = last_sess.copy()
            last_sess = np.where(has, s_, last_sess)
            later = np.isfinite(OP[x]).copy()
            for u in range(s_, x):
                later |= np.isfinite(CL[u])
            stop = held & ~has[None, :] & ~later[None, :]
            if stop.any():
                dead_val = np.where(stop, sh * np.nan_to_num(last_close), 0.0)
                proceeds = dead_val.sum(axis=1)
                sh = np.where(stop, 0.0, sh)
                # value survivors at the stopped name's last-close session (its exit date), not today's close
                Ls = int(min(last_idx[i] for i in np.where(stop.any(axis=0))[0]))
                pxL = np.broadcast_to(CL[Ls] if Ls >= e else o_e, (Pn, N))
                pxL = np.where(np.isfinite(pxL), pxL, last_close)
                px = np.where(np.isfinite(pxL), pxL, np.where(has[None, :], np.broadcast_to(c, (Pn, N)), last_close))
                cur = np.where(sh > 0, sh * np.nan_to_num(px), 0.0)
                add, left = spread(cur, proceeds)
                cur = cur + add
                cash = cash + left
                Vnow = cur.sum(axis=1) + cash
                c_amt = cost * (dead_val.sum(axis=1) + proceeds)
                scale = np.where(Vnow > 0, (Vnow - c_amt) / np.where(Vnow > 0, Vnow, 1), 1)
                cur = cur * scale[:, None]; cash = cash * scale
                good = np.isfinite(px) & (px > 0)
                sh = np.where(((sh > 0) | (add > 0)) & good, cur / np.where(good, px, 1), 0.0)
                traded += dead_val.sum(axis=1) + proceeds
        o_x = OP[x]
        can = np.isfinite(o_x) & (o_x > 0)
        lc = last_close[0] if Pn == 1 else np.nanmax(last_close, axis=0)
        sh, cash, tr = sell_stuck(sh, cash, can, o_x, lc)
        traded += tr
        Vend = np.where(can[None, :], sh * np.nan_to_num(o_x)[None, :], 0.0).sum(axis=1) + cash
        out[t] = Vend / V0 - 1
        turn[t] = traded / V0
    return out, turn


# ----------------------------------------------------------------------------- real data inputs
DATA = os.path.join(HERE, 'data')                 # git-ignored: downloads and built panels
SRC = '/workspace/prereg-struct-counts'           # SEC companyfacts + FSDS extracted earlier (recorded below)
LOWVOL = '/workspace/lowvol/data'                 # Yahoo v8 chart files (split-adjusted quote close + split events)
MEMBERSHIP = '/workspace/stock-trader/dojidad-count/sp500_hist.csv'   # fja05680/sp500 historical constituents
SEC_UA = os.environ.get('SEC_USER_AGENT', 'MondoSupreme research (paper-trading study)')
TAGS = ['EntityCommonStockSharesOutstanding', 'CommonStockSharesOutstanding',
        'WeightedAverageNumberOfSharesOutstandingBasic']   # priority order (Addendum B.2: basic, not diluted)
TAG_NS = {'EntityCommonStockSharesOutstanding': 'dei', 'CommonStockSharesOutstanding': 'us-gaap',
          'WeightedAverageNumberOfSharesOutstandingBasic': 'us-gaap'}


def backfill_acceptance(rate=5.0):
    """Addendum B.3: fill missing acceptance timestamps from the EDGAR filing index
    (data.sec.gov/submissions, acceptanceDateTime, joined on accession). Fallback: filed + 1 business
    day, 09:30 ET, only where the index has none. Writes data/acceptance.pkl. Prints counts only."""
    import time, gzip, urllib.request, urllib.error
    ed = os.path.join(DATA, 'edgar_sub')
    os.makedirs(ed, exist_ok=True)
    last = [0.0]; nreq = [0]

    def get(url, path):
        if os.path.exists(path) and os.path.getsize(path) > 0:
            return json.load(open(path))
        for attempt in range(4):
            w = 1.0 / rate - (time.time() - last[0])
            if w > 0:
                time.sleep(w)
            last[0] = time.time()
            try:
                req = urllib.request.Request(url, headers={'User-Agent': SEC_UA, 'Accept-Encoding': 'gzip'})
                with urllib.request.urlopen(req, timeout=60) as r:
                    raw = r.read()
                    if r.headers.get('Content-Encoding') == 'gzip':
                        raw = gzip.decompress(raw)
                nreq[0] += 1
                open(path, 'wb').write(raw)
                return json.loads(raw)
            except urllib.error.HTTPError as e:
                nreq[0] += 1
                if e.code == 404:
                    return None
                time.sleep(2 * (attempt + 1))
            except Exception:
                time.sleep(2 * (attempt + 1))
        return None

    def cik_index(cik):
        base = get(f'https://data.sec.gov/submissions/CIK{cik:010d}.json', os.path.join(ed, f'CIK{cik:010d}.json'))
        out = {}
        if base is None:
            return out
        def add(rec):
            for a, t in zip(rec['accessionNumber'], rec['acceptanceDateTime']):
                out[a] = t
        add(base['filings']['recent'])
        for f in base['filings'].get('files', []):
            j = get(f"https://data.sec.gov/submissions/{f['name']}", os.path.join(ed, f['name']))
            if j is not None:
                add(j)
        return out

    C = pd.read_pickle(os.path.join(SRC, 'cf_shares2.pkl'))
    S = pd.read_pickle(os.path.join(SRC, 'fsds_sub.pkl'))
    fsds = dict(zip(S.adsh, pd.to_datetime(S.accepted, errors='coerce')))
    A = C[['cik', 'accn', 'form', 'filed']].drop_duplicates('accn').copy()
    A['acc_fsds'] = A.accn.map(fsds)
    miss = A[A.acc_fsds.isna()]
    idx = {}
    for cik in sorted(set(miss.cik.astype(int))):
        idx.update(cik_index(cik))
    # timezone: EDGAR acceptanceDateTime ends in 'Z'; check against FSDS 'accepted' (Eastern)
    ok = A[A.acc_fsds.notna()]
    pairs = []
    for cik in sorted(set(ok.cik.astype(int)))[:40]:
        m = cik_index(cik)
        s = ok[ok.cik == cik]
        pairs += [(fa, m[a]) for a, fa in zip(s.accn, s.acc_fsds) if m.get(a)]
    fa = pd.Series([p[0] for p in pairs])
    txt = pd.Series([p[1] for p in pairs])
    raw = pd.to_datetime(txt.str.replace('Z', '', regex=False))
    conv = pd.to_datetime(txt, utc=True).dt.tz_convert('America/New_York').dt.tz_localize(None)
    utc = ((conv - fa).dt.total_seconds().abs().median() < (raw - fa).dt.total_seconds().abs().median())

    def to_et(t):
        if not t:
            return pd.NaT
        ts = pd.Timestamp(t)
        return ts.tz_convert('America/New_York').tz_localize(None) if (utc and ts.tzinfo) else ts.tz_localize(None)

    A['acc_edgar'] = [to_et(idx.get(a)) for a in A.accn]
    fb = A.filed + pd.offsets.BDay(1) + pd.Timedelta(hours=9, minutes=30)
    A['acc_source'] = np.where(A.acc_fsds.notna(), 'fsds', np.where(A.acc_edgar.notna(), 'edgar_index', 'filed_plus_1bd'))
    A['accepted'] = A.acc_fsds.fillna(A.acc_edgar)
    A.loc[A.acc_source == 'filed_plus_1bd', 'accepted'] = fb[A.acc_source == 'filed_plus_1bd']
    A.to_pickle(os.path.join(DATA, 'acceptance.pkl'))
    rows = C[['accn']].merge(A[['accn', 'acc_source']], on='accn').acc_source.value_counts().to_dict()
    summ = dict(accessions_total=int(len(A)), accessions_missing_before=int(len(miss)),
                filled_from_edgar_index=int((A.acc_source == 'edgar_index').sum()),
                fallback_filed_plus_1bd=int((A.acc_source == 'filed_plus_1bd').sum()),
                fact_rows_by_source={k: int(v) for k, v in rows.items()}, sec_requests=nreq[0],
                edgar_time_converted_from_utc=bool(utc), timezone_check_pairs=len(pairs))
    json.dump(summ, open(os.path.join(DATA, 'acceptance_summary.json'), 'w'), indent=1)
    print(json.dumps(summ, indent=1))
    return summ


def _yahoo_candidates(t):
    dot = t.replace('-', '.')
    out = []
    for d in (os.path.join(LOWVOL, 'yahoo'), os.path.join(LOWVOL, 'yahoo_dash'),
              '/workspace/stock-trader/dojidad-count/yahoo'):
        for nm in dict.fromkeys([t, dot]):
            p = os.path.join(d, f'{nm}.json')
            if os.path.exists(p):
                out.append(p)
    return out


def load_yahoo(t):
    """Split-adjusted quote close (Yahoo v8 'close' is split-adjusted, not dividend-adjusted) and split events.
    Picks the candidate file with the longest history (some local copies are 404 stubs or reused tickers)."""
    best = None
    for p in _yahoo_candidates(t):
        try:
            r = (json.load(open(p)).get('chart') or {}).get('result')
        except Exception:
            continue
        if not r or not r[0].get('timestamp'):
            continue
        r = r[0]
        idx = pd.to_datetime([datetime.datetime.fromtimestamp(x, datetime.timezone.utc).date() for x in r['timestamp']])
        c = pd.Series(r['indicators']['quote'][0]['close'], index=idx, dtype=float)
        c = c[~c.index.duplicated()].dropna()
        spl = []
        for e in (r.get('events') or {}).get('splits', {}).values():
            try:
                ratio = float(e['numerator']) / float(e['denominator'])
            except Exception:
                continue
            if ratio > 0:
                spl.append((pd.Timestamp(datetime.datetime.fromtimestamp(e['date'], datetime.timezone.utc).date()), ratio))
        if best is None or len(c) > len(best[0]):
            best = (c, sorted(spl))
    return best if best is not None else (None, [])


_SIP_CACHE = {}


def _sip_split_bars():
    if 'bars' not in _SIP_CACHE:
        bars = {}
        for fn in ('missing.json', 'all_split.json'):
            p = os.path.join(DATA, 'sip_split', fn)
            if os.path.exists(p):
                for k, v in json.load(open(p)).items():
                    bars[k] = v
        _SIP_CACHE['bars'] = bars
        spl = {}
        for fn in ('corp_actions.json', 'corp_actions_all.json'):
            p = os.path.join(DATA, 'sip_split', fn)
            if not os.path.exists(p):
                continue
            j = json.load(open(p))
            ca = j.get('corporate_actions', j)
            for kind in ('forward_splits', 'reverse_splits', 'stock_dividends'):
                for e in ca.get(kind, []):
                    if e.get('old_rate'):
                        spl.setdefault(e['symbol'], set()).add(
                            (pd.Timestamp(e['ex_date']), float(e['new_rate']) / float(e['old_rate'])))
        _SIP_CACHE['splits'] = {k: sorted(v) for k, v in spl.items()}
    return _SIP_CACHE['bars'], _SIP_CACHE['splits']


def load_alpaca_split(t):
    """Alpaca SIP daily closes, adjustment=split (2016-01-04 onward), plus split events from Alpaca
    corporate actions. data/sip_split/*.json (git-ignored downloads)."""
    bars, spl = _sip_split_bars()
    key = t if t in bars else t.replace('-', '.')
    if key not in bars:
        return None, []
    b = bars[key]
    if b and isinstance(b[0], dict):
        idx = pd.to_datetime([x['t'][:10] for x in b]); vals = [x['c'] for x in b]
    else:
        idx = pd.to_datetime([x[0] for x in b]); vals = [x[1] for x in b]
    c = pd.Series(vals, index=idx, dtype=float)
    c = c[~c.index.duplicated()].dropna()
    return c, spl.get(key, [])


def load_prices(t):
    """Price source rule: 2016+ prices from Alpaca SIP (adjustment=split) first; Yahoo v8 split-adjusted
    quote close only for names SIP lacks, and for sessions before 2016-01-04 (the 2015-12-31 rebalance),
    scaled to the SIP split basis on the overlap. Returns (close, splits, source label)."""
    sip, sspl = load_alpaca_split(t)
    y, yspl = load_yahoo(t)
    if sip is not None and len(sip) > 0:
        parts = [sip]
        if y is not None:
            pre = y[y.index < sip.index.min()]
            if len(pre):
                common = sip.index.intersection(y.index)[:20]
                scale = float(np.median(sip[common] / y[common])) if len(common) else 1.0
                parts.insert(0, pre * scale)
        c = pd.concat(parts)
        c = c[~c.index.duplicated()].sort_index()
        spl = sorted(set(sspl) | {x for x in yspl if x[0] < sip.index.min()})
        src = 'alpaca_sip_split' + ('+yahoo_v8_pre2016' if len(parts) > 1 else '')
        return c, spl, src
    if y is not None:
        return y, yspl, 'yahoo_v8_split_adj_close_fallback'
    return None, [], None


def ticker_cik_map():
    t2c = pd.read_pickle(os.path.join(SRC, 't2c.pkl'))
    ct = json.load(open(os.path.join(SRC, 'company_tickers.json')))
    for v in ct.values():
        t2c.setdefault(v['ticker'].upper().replace('.', '-'), int(v['cik_str']))
    # former symbols of Paramount (CIK 813828), absent from the current ticker map
    for t in ('CBS', 'VIAB', 'VIAC'):
        t2c.setdefault(t, 813828)
    return t2c


def build_share_facts():
    """Share-count observations per CIK and tag, with acceptance time (ET) and class summing.
    Sources: companyfacts extract cf_shares2.pkl (dei, us-gaap CommonStock, diluted) and companyfacts.zip
    for WeightedAverageNumberOfSharesOutstandingBasic; FSDS num (shares_all.pkl, with segments) to sum
    share classes when companyfacts has no undimensioned total."""
    import zipfile
    C = pd.read_pickle(os.path.join(SRC, 'cf_shares2.pkl'))
    C = C[C.tag.isin(TAGS[:2])][['cik', 'tag', 'start', 'end', 'val', 'accn', 'form', 'filed']].copy()
    A = pd.read_pickle(os.path.join(DATA, 'acceptance.pkl'))
    t2c = ticker_cik_map()
    H = pd.read_csv(MEMBERSHIP)
    H['date'] = pd.to_datetime(H.date)
    ever = set()
    for _, r in H[H.date >= '2013-01-01'].iterrows():
        ever |= {t.replace('.', '-') for t in r.tickers.split(',')}
    ciks = sorted({t2c[t] for t in ever if t in t2c})
    # basic weighted-average shares from companyfacts bulk
    z = zipfile.ZipFile(os.path.join(SRC, 'companyfacts.zip'))
    names = set(z.namelist())
    rows = []
    for c in ciks:
        n = f'CIK{c:010d}.json'
        if n not in names:
            continue
        j = json.loads(z.read(n))
        for x in j.get('facts', {}).get('us-gaap', {}).get('WeightedAverageNumberOfSharesOutstandingBasic', {}) \
                .get('units', {}).get('shares', []):
            rows.append((c, 'WeightedAverageNumberOfSharesOutstandingBasic', x.get('start'), pd.Timestamp(x['end']),
                         float(x['val']), x['accn'], x.get('form'), pd.Timestamp(x['filed'])))
    B = pd.DataFrame(rows, columns=['cik', 'tag', 'start', 'end', 'val', 'accn', 'form', 'filed'])
    F = pd.concat([C, B], ignore_index=True)
    F['cik'] = F.cik.astype(int)
    F = F[F.cik.isin(ciks) & (F.val > 0)]
    F['start'] = pd.to_datetime(F.start, errors='coerce')
    # acceptance: from the backfill table; accessions not in it fall back to filed + 1 business day
    amap = A.set_index('accn')[['accepted', 'acc_source']]
    F = F.merge(amap, left_on='accn', right_index=True, how='left')
    miss = F.accepted.isna()
    F.loc[miss, 'accepted'] = F.loc[miss, 'filed'] + pd.offsets.BDay(1) + pd.Timedelta(hours=9, minutes=30)
    F.loc[miss, 'acc_source'] = 'filed_plus_1bd'
    # basic: keep the longest duration per (cik, accn, end) (annual figure in 10-K, quarter in 10-Q)
    b = F.tag == TAGS[2]
    Fb = F[b].copy()
    Fb['dur'] = (Fb.end - Fb.start).dt.days.fillna(0)
    Fb = Fb.sort_values('dur').groupby(['cik', 'accn', 'end'], as_index=False).tail(1)
    Fo = F[~b].drop_duplicates(['cik', 'tag', 'accn', 'end', 'val'])
    Fo = Fo.groupby(['cik', 'tag', 'accn', 'end'], as_index=False).agg(
        val=('val', 'first'), accepted=('accepted', 'max'), filed=('filed', 'first'), form=('form', 'first'))
    Fb = Fb[['cik', 'tag', 'accn', 'end', 'val', 'accepted', 'filed', 'form']]
    # FSDS class rows: sum distinct classes per (adsh, tag, ddate) when >= 2 classes and no undimensioned total
    N = pd.read_pickle(os.path.join(SRC, 'shares_all.pkl'))
    N = N[N.tag.isin(TAGS) & (N.uom == 'shares') & N.coreg.isna()].copy()
    S = pd.read_pickle(os.path.join(SRC, 'fsds_sub.pkl'))[['adsh', 'cik']]
    S['cik'] = S.cik.astype(int)
    N = N.merge(S, on='adsh')
    N = N[N.cik.isin(ciks)]
    N['end'] = pd.to_datetime(N.ddate, format='%Y%m%d', errors='coerce')
    N['v'] = pd.to_numeric(N.value, errors='coerce')
    N = N[N.v > 0]
    seg = N.segments.fillna('')
    N['cls'] = seg.str.extract(r'ClassOfStock=([^;]+);')[0]
    other_dims = seg.str.replace(r'ClassOfStock=[^;]+;', '', regex=True).str.strip() != ''
    cls_rows = N[N.cls.notna() & ~other_dims]
    totals = set(zip(N[seg == ''].adsh, N[seg == ''].tag, N[seg == ''].end))
    sums = []
    for (adsh, tag, end), g in cls_rows.groupby(['adsh', 'tag', 'end']):
        if (adsh, tag, end) in totals:
            continue
        per_cls = g.groupby('cls').v.max()
        if len(per_cls) >= 2:
            sums.append((int(g.cik.iloc[0]), tag, adsh, end, float(per_cls.sum())))
    CS = pd.DataFrame(sums, columns=['cik', 'tag', 'accn', 'end', 'val'])
    have = set(zip(Fo.accn, Fo.tag, Fo.end))
    CS = CS[[k not in have for k in zip(CS.accn, CS.tag, CS.end)]]
    CS = CS.merge(A.set_index('accn')[['accepted']], left_on='accn', right_index=True, how='left')
    CS = CS[CS.accepted.notna()]
    Fo = pd.concat([Fo, CS], ignore_index=True)
    facts = pd.concat([Fo, Fb], ignore_index=True)
    facts.attrs['class_sums_added'] = len(CS)
    return facts, dict(class_sum_observations_added=int(len(CS)), basic_observations=int(len(Fb)),
                       fact_rows_fallback_acceptance=int((F.acc_source == 'filed_plus_1bd').sum()))


class Shares:
    def __init__(self, facts, splits):
        self.g = {c: g.sort_values('accepted') for c, g in facts.groupby('cik')}
        self.splits = splits

    def factor(self, t, after, until):
        f = 1.0
        for dt, r in self.splits.get(t, []):
            if dt > after and dt <= until:
                f *= r
        return f

    def _obs(self, g, tag, when, d):
        x = g[(g.tag == tag) & (g.accepted < when) & (g.end <= d) & (g.end > d - pd.Timedelta(days=460))]
        if len(x) == 0:
            return None
        e1 = x.end.max()
        y = x[x.end == e1].sort_values('accepted')
        return y.iloc[-1]

    def _prior(self, g, tag, e1, when, lo, hi, back):
        x = g[(g.tag == tag) & (g.accepted < when) & (g.end <= e1 - pd.Timedelta(days=lo)) &
              (g.end >= e1 - pd.Timedelta(days=hi))]
        if len(x) == 0:
            return None
        target = e1 - pd.Timedelta(days=back)
        x = x.assign(dist=(x.end - target).abs()).sort_values(['dist', 'accepted'])
        e0 = x.end.iloc[0]
        return x[x.end == e0].sort_values('accepted').iloc[-1]

    def ni(self, cik, t, d, when, horizon=12):
        """NI = ln(S1/S0), same tag for S0 and S1 (Addendum B.2), split-adjusted to d. Returns (ni, S1_adj, tag)."""
        g = self.g.get(cik)
        if g is None:
            return None
        lo, hi, back = (300, 430, 365) if horizon == 12 else (660, 800, 730)
        for tag in TAGS:
            s1 = self._obs(g, tag, when, d)
            if s1 is None:
                continue
            s0 = self._prior(g, tag, s1.end, when, lo, hi, back)
            if s0 is None:
                continue          # same-source rule: try the next tag only if this tag gives no valid pair
            a1 = s1.val * self.factor(t, s1.end, d)
            a0 = s0.val * self.factor(t, s0.end, d)
            if a0 <= 0 or a1 <= 0:
                continue
            return float(np.log(a1 / a0)), float(a1), tag
        return None


# ----------------------------------------------------------------------------- cap weights
def splits_after(splits, d):
    """Product of split ratios with ex-date strictly after d (splits on d are already in d's close)."""
    f = 1.0
    for dt, r in splits:
        if pd.Timestamp(dt) > pd.Timestamp(d):
            f *= r
    return f


def cap_weight_mcap(split_adj_close_d, shares_adj_to_d, splits, d):
    """Market cap at rebalance date d on ONE split basis: the basis as of d.

    Price: the stored close is split-adjusted to TODAY (Yahoo v8 quote close / Alpaca adjustment=split).
    Multiplying it by the product of split ratios with ex-date > d undoes those later splits and gives
    the close on the basis as of d, i.e. the raw close at d (up to the split adjustment itself).
    Shares: S1 as reported, adjusted only for splits with ex-date after the observation date and up to d
    (Shares.factor(..., d)), i.e. also on the basis as of d.
    So a split AFTER d changes neither factor, and weight = raw close(d) x as-reported shares adjusted
    for splits up to d (Addendum B.1). Adjusting both fully to today would give the same product only if
    both were moved by the same later splits; mixing today's price with shares adjusted to d is wrong.
    """
    return float(split_adj_close_d) * splits_after(splits, d) * float(shares_adj_to_d)


def build_real_panel(with_returns=False):
    """Point-in-time monthly panel. With with_returns=False (panel-only) no holding-period return is
    computed or stored: only membership, price availability on d, split-adjusted closes on d, share
    counts and NI."""
    facts, finfo = build_share_facts()
    t2c = ticker_cik_map()
    H = pd.read_csv(MEMBERSHIP)
    H['date'] = pd.to_datetime(H.date)
    H = H.sort_values('date')
    spy_close, _ = load_yahoo('SPY')
    cal = spy_close.index
    me = pd.Series(cal, index=cal).groupby(cal.to_period('M')).max()
    reb = [pd.Timestamp(x) for x in me.values if pd.Timestamp('2015-12-01') <= pd.Timestamp(x) <= pd.Timestamp('2026-10-31')]
    months = [(d + pd.offsets.MonthBegin(1)).strftime('%Y-%m') for d in reb]
    ever = set()
    for _, r in H[H.date >= '2015-11-01'].iterrows():
        ever |= {t.replace('.', '-') for t in r.tickers.split(',')}
    tickers = sorted(ever)
    closes, splits, psrc = {}, {}, {}
    for t in tickers:
        c, s, srcname = load_prices(t)
        closes[t] = c
        splits[t] = s
        psrc[t] = srcname
    SH = Shares(facts, splits)
    T, Nn = len(reb), len(tickers)
    ti = {t: i for i, t in enumerate(tickers)}
    member = np.zeros((T, Nn), bool); priced = np.zeros((T, Nn), bool)
    ni = np.full((T, Nn), np.nan); ni24 = np.full((T, Nn), np.nan)
    mcap = np.full((T, Nn), np.nan); px = np.full((T, Nn), np.nan)
    tag_used = collections.Counter()
    unmapped = set()
    hd = H.date.values
    for k, d in enumerate(reb):
        j = np.searchsorted(hd, np.datetime64(d), side='right') - 1
        mem = [t.replace('.', '-') for t in H.tickers.iloc[j].split(',')]
        nxt = cal[cal > d]
        entry = (nxt[0] if len(nxt) else d + pd.Timedelta(days=1)) + pd.Timedelta(hours=9, minutes=30)
        for t in mem:
            if t not in ti:
                continue
            i = ti[t]
            member[k, i] = True
            c = closes.get(t)
            if c is not None and d in c.index and np.isfinite(c.loc[d]):
                priced[k, i] = True
                px[k, i] = float(c.loc[d])
            ck = t2c.get(t)
            if ck is None:
                unmapped.add(t)
                continue
            r12 = SH.ni(ck, t, d, entry, 12)
            if r12 is not None:
                ni[k, i] = r12[0]
                tag_used[r12[2]] += 1
                if priced[k, i]:
                    mcap[k, i] = cap_weight_mcap(px[k, i], r12[1], splits.get(t, []), d)
            r24 = SH.ni(ck, t, d, entry, 24)
            if r24 is not None:
                ni24[k, i] = r24[0]
    P = Panel(months=months, reb=[d.strftime('%Y-%m-%d') for d in reb], tickers=tickers, member=member,
              priced=priced, ret=None, exitret=None, mcap=mcap, ni=ni, ni24=ni24, spy=None, rf=None,
              label='REAL point-in-time panel (panel-only: no returns)')
    info = dict(finfo, tag_used_for_ni12={k: int(v) for k, v in tag_used.items()},
                unmapped_member_tickers=sorted(unmapped), tickers=Nn,
                price_source_counts={k: int(v) for k, v in collections.Counter(str(x) for x in psrc.values()).items()},
                no_price_series=sorted(t for t, x in psrc.items() if x is None), rebalance_dates=T,
                sources=dict(shares='SEC XBRL companyfacts bulk (/workspace/prereg-struct-counts/companyfacts.zip, cf_shares2.pkl); class rows from SEC FSDS num (shares_all.pkl)',
                             acceptance='SEC FSDS sub.txt accepted; EDGAR filing index data.sec.gov/submissions (Addendum B.3)',
                             prices='Alpaca SIP daily, adjustment=split, 2016-01-04 onward (data/sip_split, downloaded 2026-12-21; Stock Trader backfill for delisted names); Yahoo v8 chart split-adjusted quote close only as fallback and before 2016-01-04; split events from Alpaca corporate actions and Yahoo',
                             membership='fja05680/sp500 historical constituents (/workspace/stock-trader/dojidad-count/sp500_hist.csv)'))
    if with_returns:
        P = attach_holding_returns(P)
    return P, info


def restrict_scored(P):
    """Keep only rebalances FIRST_REB_MONTH..LAST_REB_MONTH (Addendum E): the 2015-12-31 rebalance is not
    held and the 2026-11-30 rebalance is not scored. The first kept row pays the initial buy."""
    keep = np.where(scored_rows(P))[0]
    for a in ('member', 'priced', 'mcap', 'ni', 'ni24', 'ret', 'exitret', 'spy', 'rf', 'entry_i', 'exit_i'):
        v = getattr(P, a, None)
        if v is not None:
            setattr(P, a, v[keep])
    P.months = [P.months[i] for i in keep]
    P.reb = [P.reb[i] for i in keep]
    P.T = len(keep)
    return P


def panel_only():
    P, info = build_real_panel(with_returns=False)
    os.makedirs(DATA, exist_ok=True)
    cov = coverage(P)
    cov['ni24_eligible'] = [int((P.member[t] & P.priced[t] & ~np.isnan(P.ni24[t])).sum()) for t in range(P.T)]
    cov['unpriced'] = cov.members - cov.priced
    cov['priced_no_ni'] = cov.priced - cov.eligible
    out = os.path.join(DATA, 'panel_only')
    os.makedirs(out, exist_ok=True)
    cov.to_csv(os.path.join(out, 'coverage_monthly.csv'), index=False)
    pickle.dump(P, open(os.path.join(DATA, 'panel_real_panelonly.pkl'), 'wb'))

    def w(a, b):
        m = win(P, a, b)
        return dict(months=int(m.sum()), min=float(cov.coverage[m].min()),
                    min_month=cov.month[m].iloc[int(np.argmin(cov.coverage[m].values))],
                    mean=float(cov.coverage[m].mean()))
    under = cov[(cov.coverage < 0.90) & scored_rows(P)]
    summ = dict(dev=w(*DEV), test=w(*TEST), recent=w(*RECENT),
                months_under_90pct=under[['month', 'coverage']].round(4).values.tolist(),
                bounded_rule_months_touched=dict(dev=int(((cov.coverage < 0.90) & win(P, *DEV)).sum()),
                                                 test=int(((cov.coverage < 0.90) & win(P, *TEST)).sum())),
                by_year={str(y): dict(mean=round(float(g.coverage.mean()), 4), min=round(float(g.coverage.min()), 4))
                         for y, g in cov.groupby(cov.month.str[:4])},
                info=info)
    json.dump(summ, open(os.path.join(out, 'coverage_summary.json'), 'w'), indent=1, default=str)
    print(json.dumps(summ, indent=1, default=str))
    return summ


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('mode', nargs='?', default=None, choices=['backfill', 'real'])
    ap.add_argument('--panel-only', action='store_true',
                    help='build the real point-in-time panel and the Addendum B coverage recount; no returns')
    a = ap.parse_args()
    if a.mode == 'backfill':
        backfill_acceptance()
    elif a.panel_only:
        panel_only()
    elif a.mode == 'real':
        P, _ = build_real_panel(with_returns=True)
        P = restrict_scored(P)
        print(run(P, os.path.join(HERE, 'results'), synthetic=False))
    else:
        ap.print_help()


if __name__ == '__main__':
    main()
