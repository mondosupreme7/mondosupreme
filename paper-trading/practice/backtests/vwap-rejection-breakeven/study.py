"""Saturday 2026-12-19 study: VWAP-rejection shorts, breakeven stop at +1R vs keeping the original stop.
PAPER ONLY, simulated money, not advice. Pre-registration: PREREG.md (committed before any result).

Pipeline (one script):
  python3 study.py screen   -> runs the 6 variants on DEV only (2024-06-01..2025-06-30), writes screen_dev.json,
                               results_dev.csv, and applies the dev-screen rule.
  python3 study.py controls <dev|test> -> controls (a) random entry and (b) SPY short over the same minutes, plus
                               SPY buy-and-hold, from the saved per-trade dumps; writes controls_<win>.json.
  python3 study.py test     -> runs the TEST window (2025-07-01..2026-11-30) once, only if the screen passed;
                               writes results_test.json, results_test.csv, quarters_test.csv. Refuses if the dev screen failed.
Engine: study1-sip/sim.py (port of the live engine rules v1.1). Its source is loaded unchanged except for one
exit-management hook (breakeven trigger per setup), inserted by exact string replacement; P0 must reproduce sim.py.
Bars: harness Alpaca caches /workspace/dt-backtest/data/days (IEX, primary) and days_sip (SIP, sensitivity).
Per-trade dumps go to results/ (git-ignored).
"""
import sys, os, glob, json, pickle, random
from datetime import date, datetime
from concurrent.futures import ProcessPoolExecutor
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
SIM = os.path.join(HERE, '..', 'study1-sip', 'sim.py')
DATA = {'iex': '/workspace/dt-backtest/data/days', 'sip': '/workspace/dt-backtest/data/days_sip'}
WINDOWS = {'dev': (date(2024, 6, 1), date(2025, 6, 30)), 'test': (date(2025, 7, 1), date(2026, 11, 30))}
COSTS = [0.0005, 0.0010, 0.0015]
SPECS = [('iex', 0.85), ('sip', 0.85), ('iex', 0.0)]   # first = primary
# be rule: ('touch', k) move stop to entry when a bar trades k*R in favour; ('close', k) only on a completed close;
# None = never move. 'vr' applies to VWAP-rejection shorts, 'other' to every other setup.
VARIANTS = {
    'P0_baseline_BE_1R':        {'vr': ('touch', 1.0), 'other': ('touch', 1.0)},
    'P1_VR_no_breakeven':       {'vr': None,           'other': ('touch', 1.0)},
    'P2_VR_BE_0.5R':            {'vr': ('touch', 0.5), 'other': ('touch', 1.0)},
    'P3_VR_BE_1.5R':            {'vr': ('touch', 1.5), 'other': ('touch', 1.0)},
    'P4_VR_BE_1R_on_close':     {'vr': ('close', 1.0), 'other': ('touch', 1.0)},
    'P5_all_setups_no_breakeven': {'vr': None,         'other': None},
}
PRIMARY = 'P1_VR_no_breakeven'

OLD = """            one_r = p['entry'] + p['rps'] if lng else p['entry'] - p['rps']
            if not p['beMoved'] and ((b['h'] >= one_r) if lng else (b['l'] <= one_r)):
                p['beMoved'] = True; p['stop'] = p['entry']"""
NEW = """            rule = var['be']['vr' if p['setup'] == 'VWAP rejection' else 'other']
            if rule is not None and not p['beMoved']:
                k = rule[1]; lvl = p['entry'] + k * p['rps'] if lng else p['entry'] - k * p['rps']
                px = b['c'] if rule[0] == 'close' else (b['h'] if lng else b['l'])
                if (px >= lvl) if lng else (px <= lvl):
                    p['beMoved'] = True; p['stop'] = p['entry']"""

def load_sim(patched=True):
    src = open(SIM).read()
    if patched:
        assert src.count(OLD) == 1, 'sim.py breakeven block not found exactly once'
        src = src.replace(OLD, NEW)
    ns = {'__file__': SIM, '__name__': 'sim_patched'}
    exec(compile(src, SIM, 'exec'), ns)
    return ns

def files_for(src, win):
    a, b = WINDOWS[win]
    return sorted(f for f in glob.glob(DATA[src] + '/*.pkl') if a <= date.fromisoformat(os.path.basename(f)[:10]) <= b)

def one_day(args):
    f, min_cov = args
    S = load_sim(True); O = load_sim(False)
    day = pickle.load(open(f, 'rb')); out = []; cov = None
    cands = day['candidates']
    cov = dict(date=str(day['date']), cands=len(cands), cov85=sum(1 for c in cands if c['coverage'] >= 0.85))
    for vn, be in VARIANTS.items():
        for c in COSTS:
            tr, _ = S['run_day'](day, {'be': be}, c, min_cov=min_cov)
            if vn == 'P0_baseline_BE_1R':   # reproduction check against the unmodified engine
                tr0, _ = O['run_day'](day, {}, c, min_cov=min_cov)
                assert [(t['symbol'], round(t['r'], 9)) for t in tr0] == [(t['symbol'], round(t['r'], 9)) for t in tr], 'P0 != sim.py'
            for t in tr:
                spy = spy_short_ret(day, t)
                out.append(dict(variant=vn, cost=c, date=str(t['date']), symbol=t['symbol'], side=t['side'], setup=t['setup'],
                                entryEt=t['entryDt'].strftime('%H:%M'), exitEt=t['exitDt'].strftime('%H:%M'),
                                exitReason=t['exitReason'], entryTs=t['entryTs'], exitTs=int(t['exitDt'].timestamp()),
                                entry=t['entry'], rps=t['rps'], stopPct=t['stopPct'], beMoved=t['beMoved'],
                                r=t['r'], spyShortR=spy))
    return out, cov

def spy_short_ret(day, t):
    """SPY return from entry minute to exit minute, signed for a short, in units of the trade's own 1R (fraction)."""
    sb = {x['t']: x for x in day['bars'].get('SPY', [])}
    e = sb.get(t['entryTs']); x = sb.get(int(t['exitDt'].timestamp()))
    if e is None or x is None:
        ks = sorted(sb); prev = [k for k in ks if k <= int(t['exitDt'].timestamp())]
        if e is None or not prev: return np.nan
        x = sb[prev[-1]]
    return -(x['c'] / e['o'] - 1) / t['stopPct']

def run_window(win, workers=3):
    os.makedirs(os.path.join(HERE, 'results'), exist_ok=True)
    frames = {}; covs = {}
    for src, mc in SPECS:
        fs = files_for(src, win)
        rows = []; cv = []
        with ProcessPoolExecutor(max_workers=workers) as ex:
            for out, cov in ex.map(one_day, [(f, mc) for f in fs], chunksize=4):
                rows += out; cv.append(cov)
        df = pd.DataFrame(rows); df['src'] = src; df['min_cov'] = mc
        frames[(src, mc)] = df; covs[(src, mc)] = pd.DataFrame(cv)
        df.to_csv(os.path.join(HERE, 'results', f'trades_{src}_cov{int(mc*100)}_{win}.csv'), index=False)
        print(win, src, mc, len(fs), 'sessions', len(df), 'rows', flush=True)
    return frames, covs

def cluster_ci(d, col='r', n=5000, seed=7):
    """Day-clustered bootstrap 95% CI of the mean."""
    if len(d) == 0: return [None, None]
    g = d.groupby('date')[col].agg(['sum', 'count'])
    rng = np.random.default_rng(seed); idx = rng.integers(0, len(g), size=(n, len(g)))
    m = g['sum'].values[idx].sum(1) / g['count'].values[idx].sum(1)
    return [float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))]

def summarize(df, setup='VWAP rejection'):
    res = {}
    for vn in VARIANTS:
        res[vn] = {}
        for c in COSTS:
            d = df[(df.variant == vn) & (df.cost == c)]
            if setup: d = d[d.setup == setup]
            res[vn][f'{c:.4f}'] = dict(trades=int(len(d)), days=int(d.date.nunique()),
                meanR=round(float(d.r.mean()), 4) if len(d) else None,
                ci95=[round(x, 4) for x in cluster_ci(d)] if len(d) else None,
                winRate=round(float((d.r > 0).mean()), 3) if len(d) else None,
                exits=d.exitReason.value_counts().to_dict())
    return res

def quarters(df, vn, c, setup='VWAP rejection'):
    d = df[(df.variant == vn) & (df.cost == c)]
    if setup: d = d[d.setup == setup]
    d = d.assign(q=pd.to_datetime(d.date).dt.to_period('Q').astype(str))
    return d.groupby('q').r.agg(['count', 'mean']).round(4).reset_index()

def random_control(df, src, vn, c, draws=1000, seed=11):
    """Control (a): same session and name, short at the open of a random minute 10:00..last entry, same stop %,
    same exit rule as the variant (P1: no breakeven), same costs."""
    S = load_sim(True); D = S['D']
    d = df[(df.variant == vn) & (df.cost == c) & (df.setup == 'VWAP rejection')]
    if len(d) == 0: return None
    rule = VARIANTS[vn]['vr']
    rng = random.Random(seed); sims = []
    cache = {}
    trades = list(d.itertuples())
    per_draw = np.zeros((draws, len(trades)))
    for j, t in enumerate(trades):
        if t.date not in cache:
            cache[t.date] = pickle.load(open(os.path.join(DATA[src], t.date + '.pkl'), 'rb'))
        day = cache[t.date]; st = D.session_times(day['date'])
        bars = day['bars'].get(t.symbol, [])
        lo = datetime.combine(day['date'], datetime.min.time()).replace(hour=10, tzinfo=st['open'].tzinfo).timestamp()
        elig = [b for b in bars if lo <= b['t'] < st['last_entry'].timestamp()]
        for k in range(draws):
            if not elig: per_draw[k, j] = np.nan; continue
            b0 = rng.choice(elig)
            per_draw[k, j] = sim_short(bars, b0, t.stopPct, rule, c, st['flatten'].timestamp())
    means = np.nanmean(per_draw, axis=1)
    actual = float(d.r.mean())
    return dict(draws=draws, controlMeanR=round(float(means.mean()), 4),
                control95=[round(float(np.percentile(means, 2.5)), 4), round(float(np.percentile(means, 97.5)), 4)],
                actualMeanR=round(actual, 4), p=round(float((means >= actual).mean()), 4))

def sim_short(bars, b0, stop_pct, rule, slip, flat_ts):
    entry = b0['o'] * (1 - slip); stop = entry * (1 + stop_pct); rps = stop - entry
    tgt = entry - 2 * rps; be = False
    after = [b for b in bars if b['t'] >= b0['t']]
    for b in after:
        if b['t'] >= flat_ts:
            return ((entry - b['o'] * (1 + slip)) / rps)
        if b['h'] >= stop:
            return (entry - max(b['o'], stop) * (1 + slip)) / rps
        if b is not b0 and b['l'] <= tgt:
            return (entry - min(b['o'], tgt) * (1 + slip)) / rps
        if b is b0: continue
        if rule is not None and not be:
            lvl = entry - rule[1] * rps; px = b['c'] if rule[0] == 'close' else b['l']
            if px <= lvl: be = True; stop = entry
    lb = after[-1]
    return (entry - lb['c'] * (1 + slip)) / rps

def paired(df, c):
    """P1 - P0 on VWAP-rejection shorts matched by date+symbol (entries are identical unless slot timing shifts)."""
    a = df[(df.variant == PRIMARY) & (df.cost == c) & (df.setup == 'VWAP rejection')][['date', 'symbol', 'r', 'entryTs']]
    b = df[(df.variant == 'P0_baseline_BE_1R') & (df.cost == c) & (df.setup == 'VWAP rejection')][['date', 'symbol', 'r', 'entryTs']]
    m = a.merge(b, on=['date', 'symbol'], suffixes=('_p1', '_p0'))
    m = m.assign(r=m.r_p1 - m.r_p0)
    return dict(pairs=int(len(m)), sameEntry=int((m.entryTs_p1 == m.entryTs_p0).sum()),
                meanDiffR=round(float(m.r.mean()), 4) if len(m) else None,
                ci95=[round(x, 4) for x in cluster_ci(m)] if len(m) else None,
                changed=int((m.r.abs() > 1e-9).sum()))

def coverage(cv):
    tot = int(cv.cands.sum()); ok = int(cv.cov85.sum())
    return dict(sessions=int(len(cv)), candidateNameDays=tot, cov85=ok, shareCov85=round(ok / tot, 4) if tot else None)

def loser_bound(cv, d_primary, c):
    """Missing candidate name-days (coverage < 85%) imputed as -1R trades at the observed VR trigger rate per covered name-day."""
    miss = int(cv.cands.sum() - cv.cov85.sum()); ok = int(cv.cov85.sum())
    rate = len(d_primary) / ok if ok else 0
    imp = miss * rate
    n = len(d_primary); mean = float(d_primary.r.mean()) if n else 0
    bound = (mean * n - 1.0 * imp) / (n + imp) if (n + imp) else None
    return dict(missingCandNameDays=miss, vrTradesPerCoveredNameDay=round(rate, 5), imputedTrades=round(imp, 1),
                loserBoundMeanR=round(bound, 4) if bound is not None else None, cost=c)

def screen():
    frames, covs = run_window('dev')
    out = dict(window='dev 2024-06-01..2025-06-30', prereg='PREREG.md', specs={})
    rows = []
    for (src, mc), df in frames.items():
        key = f'{src}_cov{int(mc*100)}'
        s = summarize(df)
        book = summarize(df, setup=None)
        prim = df[(df.variant == PRIMARY) & (df.cost == 0.001) & (df.setup == 'VWAP rejection')]
        out['specs'][key] = dict(vwap_rejection=s, book=book, coverage=coverage(covs[(src, mc)]),
                                 loserBound=loser_bound(covs[(src, mc)], prim, 0.001),
                                 paired_P1_minus_P0={f'{c:.4f}': paired(df, c) for c in COSTS},
                                 quarters_P1_010=quarters(df, PRIMARY, 0.001).to_dict('records'))
        for vn in VARIANTS:
            r = s[vn]
            rows.append(dict(spec=key, variant=vn, trades=r['0.0010']['trades'], meanR_005=r['0.0005']['meanR'],
                             meanR_010=r['0.0010']['meanR'], meanR_015=r['0.0015']['meanR'],
                             ci_low_010=r['0.0010']['ci95'][0] if r['0.0010']['ci95'] else None,
                             ci_high_010=r['0.0010']['ci95'][1] if r['0.0010']['ci95'] else None))
    prim = out['specs']['iex_cov85']['vwap_rejection'][PRIMARY]['0.0010']
    n, m = prim['trades'], prim['meanR']
    passed = n >= 75 and m is not None and m > 0.05
    out['screen'] = dict(primary=PRIMARY, spec='iex_cov85', trades=n, meanR_010=m,
                         rule='stop if trades < 75 or mean R at 0.10%/side <= +0.05R', passed=bool(passed))
    json.dump(out, open(os.path.join(HERE, 'screen_dev.json'), 'w'), indent=1, default=str)
    pd.DataFrame(rows).to_csv(os.path.join(HERE, 'results_dev.csv'), index=False)
    print(json.dumps(out['screen']))

def controls(win):
    out = {}
    for src, mc in SPECS:
        key = f'{src}_cov{int(mc*100)}'
        df = pd.read_csv(os.path.join(HERE, 'results', f'trades_{src}_cov{int(mc*100)}_{win}.csv'))
        o = {}
        for c in COSTS:
            o[f'random_{c:.4f}'] = random_control(df, src, PRIMARY, c)
            d = df[(df.variant == PRIMARY) & (df.cost == c) & (df.setup == 'VWAP rejection')]
            o[f'spyShort_{c:.4f}'] = dict(trades=int(d.spyShortR.notna().sum()), spyShortMeanR=round(float(d.spyShortR.mean()), 4),
                                          P1MeanR=round(float(d.r.mean()), 4))
        fs = files_for(src, win); a = pickle.load(open(fs[0], 'rb')); b = pickle.load(open(fs[-1], 'rb'))
        o['spyBuyHold'] = dict(firstSession=str(a['date']), lastSession=str(b['date']),
                               fromPriorClose=a['spy']['prevClose'], toLastClose=b['bars']['SPY'][-1]['c'],
                               ret=round(b['bars']['SPY'][-1]['c'] / a['spy']['prevClose'] - 1, 4))
        out[key] = o
    json.dump(out, open(os.path.join(HERE, f'controls_{win}.json'), 'w'), indent=1)
    print(json.dumps(out))

def test():
    sc = json.load(open(os.path.join(HERE, 'screen_dev.json')))['screen']
    if not sc['passed']:
        raise SystemExit('dev screen failed; test window is not run (PREREG section 7)')
    raise SystemExit('test stage not reached')

if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'screen': screen()
    elif cmd == 'controls': controls(sys.argv[2])
    elif cmd == 'test': test()
    else: raise SystemExit('usage: study.py screen|test')
