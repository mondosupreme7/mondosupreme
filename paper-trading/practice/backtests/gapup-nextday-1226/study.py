#!/usr/bin/env python3
"""Next-day continuation after unlabeled high-RVOL gap-ups (Saturday Dec 26, 2026). Paper research only.

Usage: python3 study.py dev | python3 study.py test
`test` refuses to run unless dev_pass.json says V1 passed dev (pre-registered kill condition).
Inputs (box only, not committed):
  events: /workspace/catalyst-study/repo/paper-trading/practice/backtests/catalyst-events/events_all.csv
  prices: /workspace/dt-backtest/data/daily_sip.pkl + daily_sip_ext.pkl (Alpaca SIP daily, adjustment=all)
Rules: PREREG.md in this folder.
"""
import json, os, sys
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
EVENTS = '/workspace/catalyst-study/repo/paper-trading/practice/backtests/catalyst-events/events_all.csv'
PX = ['/workspace/dt-backtest/data/daily_sip.pkl', '/workspace/dt-backtest/data/daily_sip_ext.pkl']
SEED = 20261226
STOP = 0.04
NDRAW = 1000
NBOOT = 10000


def load():
    ev = pd.read_csv(EVENTS, parse_dates=['date'])
    d = pd.concat([pd.read_pickle(p) for p in PX]).drop_duplicates(['sym', 'date'])
    d['date'] = pd.to_datetime(d['date'])
    d = d.sort_values(['sym', 'date']).reset_index(drop=True)
    g = d.groupby('sym')
    d['pc'] = g['c'].shift(1)
    d['adv'] = g['v'].transform(lambda s: s.shift(1).rolling(63, min_periods=40).mean()) * d['pc']
    for col in ['o', 'h', 'l', 'c', 'date']:
        d['n_' + col] = g[col].shift(-1)
    d['elig'] = (d.pc >= 5) & (d.adv >= 50e6) & (d.v > 0)
    spy = d[d.sym == 'SPY'].set_index('date').sort_index()
    spy['sma200'] = spy.c.rolling(200, min_periods=200).mean()
    return ev, d, spy


def leg_ret(entry, low, close, c):
    """Long from entry, 4% stop checked on the exit session's low, else exit at close. Gross and net."""
    stop = entry * (1 - STOP)
    stopped = low <= stop
    exitp = np.where(stopped, stop, close)
    gross = exitp / entry - 1
    net = exitp * (1 - c) / (entry * (1 + c)) - 1
    return gross, net, stopped


def trades(ev, d, spy, window, variant):
    e = ev[ev.window == window].copy()
    if variant == 'V6':
        e = e[e.direction == 'up']
    else:
        e = e[(e.catalyst_type == 'none') & (e.direction == 'up')]
    cols = ['sym', 'date', 'o', 'c', 'n_o', 'n_l', 'n_c', 'n_date']
    m = e.merge(d[cols], left_on=['ticker', 'date'], right_on=['sym', 'date'], how='left')
    n_all = len(m)
    m = m[m.n_o.notna() & (m.n_o > 0) & m.n_c.notna()].copy()
    if variant == 'V2':
        m = m[m.c > m.o]
    if variant == 'V3':
        m = m[m.gap_pct >= 5]
    if variant == 'V4':
        above = (spy.c > spy.sma200)
        m = m[m.date.map(above).fillna(False).astype(bool)]
    if variant == 'V5':
        entry, low, close = m.c.values, m.n_l.values, m.n_c.values
    else:
        entry, low, close = m.n_o.values, m.n_l.values, m.n_c.values
    m['entry'] = entry
    for c, tag in [(0.0005, '05'), (0.0010, '10')]:
        gr, nt, st = leg_ret(entry, low, close, c)
        m['gross'] = gr * 100
        m['net' + tag] = nt * 100
        m['R' + tag] = nt / STOP
    m['stopped'] = st
    # benchmarks on the same window
    if variant == 'V5':
        sp = (spy.c.shift(-1) / spy.c - 1) * 100
    else:
        sp = (spy.n_c / spy.n_o - 1) * 100
    m['spy'] = m.date.map(sp)
    return m, n_all


def control_pool(d, spy, v5=False):
    el = d[d.elig & d.n_o.notna() & (d.n_o > 0) & d.n_c.notna()].copy()
    if v5:
        entry = el.c.values
    else:
        entry = el.n_o.values
    _, nt, _ = leg_ret(entry, el.n_l.values, el.n_c.values, 0.0005)
    el['cnet'] = nt * 100
    return {k: v.cnet.values for k, v in el.groupby('date')}


def clustered_lb(m, col, rng):
    groups = [v[col].values for _, v in m.groupby('date')]
    sums = np.array([g.sum() for g in groups]); cnt = np.array([len(g) for g in groups])
    G = len(groups)
    idx = rng.integers(0, G, size=(NBOOT, G))
    means = sums[idx].sum(1) / cnt[idx].sum(1)
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def summarize(m, pool, rng):
    out = {'trades': int(len(m)), 'days': int(m.date.nunique())}
    out['gross_pct'] = float(m.gross.mean())
    out['net_pct_005'] = float(m.net05.mean())
    out['net_pct_010'] = float(m.net10.mean())
    out['expR_005'] = float(m.R05.mean())
    out['expR_010'] = float(m.R10.mean())
    lb, ub = clustered_lb(m, 'R05', rng)
    out['lb95_R_005'], out['ub95_R_005'] = lb, ub
    lbp, _ = clustered_lb(m, 'net05', rng)
    out['lb95_pct_005'] = lbp
    out['stopped_share'] = float(m.stopped.mean())
    out['win_rate_005'] = float((m.net05 > 0).mean())
    q = m.groupby(m.date.dt.to_period('Q')).R05.mean()
    out['quarters'] = {str(k): round(float(v), 4) for k, v in q.items()}
    out['quarters_pos'] = int((q > 0).sum()); out['quarters_n'] = int(len(q))
    out['spy_same_window_pct'] = float(m.spy.mean())
    draws = []
    dates = m.date.values
    pools = [pool.get(pd.Timestamp(t)) for t in dates]
    for _ in range(NDRAW):
        draws.append(np.mean([p[rng.integers(len(p))] for p in pools if p is not None and len(p)]))
    draws = np.array(draws)
    out['random_ctrl_mean_pct_005'] = float(draws.mean())
    out['random_ctrl_p95_pct_005'] = float(np.percentile(draws, 95))
    out['random_ctrl_pctile'] = float((draws < m.net05.mean()).mean() * 100)
    out['excess_spy_pct'] = out['net_pct_005'] - out['spy_same_window_pct']
    out['excess_random_pct'] = out['net_pct_005'] - out['random_ctrl_mean_pct_005']
    # equal-weight daily mean, for concentration
    out['equal_day_net_pct_005'] = float(m.groupby('date').net05.mean().mean())
    return out


def verdict(s, window):
    need_q = 3 if window == 'dev' else 4
    checks = {
        'n>=150': s['trades'] >= 150,
        'expR>=0.20': s['expR_005'] >= 0.20,
        'lb95>0': s['lb95_R_005'] > 0,
        'pos_at_0.10': s['expR_010'] > 0,
        'most_quarters': s['quarters_pos'] >= need_q,
        'beats_spy': s['excess_spy_pct'] > 0,
        'beats_random': s['excess_random_pct'] > 0,
    }
    return checks, all(checks.values())


def main():
    window = sys.argv[1]
    if window == 'test':
        p = os.path.join(HERE, 'dev_pass.json')
        if not os.path.exists(p) or not json.load(open(p)).get('dev_pass'):
            sys.exit('test refused: V1 did not pass dev (pre-registered kill condition)')
    ev, d, spy = load()
    pool = control_pool(d, spy)
    pool5 = control_pool(d, spy, v5=True)
    res = {'window': window, 'source': 'Alpaca SIP daily bars (adjustment=all); catalyst-events candidate list', 'variants': {}}
    rows = []
    for v in ['V1', 'V2', 'V3', 'V4', 'V5', 'V6']:
        rng = np.random.default_rng(SEED)
        m, n_all = trades(ev, d, spy, window, v)
        s = summarize(m, pool5 if v == 'V5' else pool, rng)
        s['candidates_before_price_filter'] = n_all
        s['coverage'] = len(m) / n_all if n_all else None
        checks, ok = verdict(s, window)
        s['checks'] = checks
        s['passes_bar'] = ok
        res['variants'][v] = s
        rows.append(m.assign(variant=v)[['variant', 'date', 'ticker', 'gap_pct', 'entry', 'gross', 'net05', 'net10', 'R05', 'R10', 'stopped', 'spy']])
        print(v, json.dumps({k: s[k] for k in ['trades', 'expR_005', 'expR_010', 'lb95_R_005', 'net_pct_005', 'quarters_pos', 'quarters_n', 'excess_spy_pct', 'excess_random_pct', 'passes_bar']}))
    v1 = res['variants']['V1']
    res['study_pass'] = bool(v1['passes_bar'])
    with open(os.path.join(HERE, f'summary_{window}.json'), 'w') as f:
        json.dump(res, f, indent=1, default=str)
    pd.concat(rows).to_csv(os.path.join(HERE, f'trades_{window}.csv'), index=False)
    if window == 'dev':
        json.dump({'dev_pass': res['study_pass']}, open(os.path.join(HERE, 'dev_pass.json'), 'w'))
    print('V1 study_pass', res['study_pass'])


if __name__ == '__main__':
    main()
