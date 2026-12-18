"""Stage 2: apply earnings gate, sector cap and each pre-registered gate variant; simulate fills/exits with the live
pick evaluator; compute statistics. Paper only. Usage: evaluate.py dev|test|long"""
import sys, os, json, pickle, importlib.util
import numpy as np, pandas as pd
sys.path.insert(0, '/workspace/swing-gate-reopen/work')
from series import load_series
REPO = '/workspace/swing-gate-reopen/repo'
sys.path.insert(0, REPO + '/scripts')
spec = importlib.util.spec_from_file_location('replay', REPO + '/scripts/replay-swing-scan.py')
rp = importlib.util.module_from_spec(spec); spec.loader.exec_module(rp)
scan = rp.scan
W = '/workspace/swing-gate-reopen/work'
WIN = {'dev': ('2024-06-03', '2025-06-30'), 'test': ('2025-07-01', '2026-11-30'), 'long': ('2017-01-03', '2024-05-31')}
VARIANTS = {'V0_baseline': ('base', None), 'V1_A_2pct': ('band', 2.0), 'V2_B_2closes': ('closes', 2),
            'V3_AorB': ('or', (2.0, 2)), 'V4_A_1.5pct': ('band', 1.5), 'V5_A_2.5pct': ('band', 2.5)}

def spy_frame():
    df = pd.read_pickle('/workspace/swing-gate-reopen/data/panel_flags.pkl')
    s = df[df.sym == 'SPY'].sort_values('date').reset_index(drop=True)
    s['sma200'] = s.c.rolling(200).mean(); s['sma50'] = s.c.rolling(50).mean()
    # market_from_bars rounds the distance to 2 decimals
    s['vs200'] = ((s.c / s.sma200 - 1) * 100).round(2)
    s['vs50'] = ((s.c / s.sma50 - 1) * 100).round(2)
    return s

def gate_states(s):
    dates = s.date.tolist(); c = s.c.tolist(); m = s.sma200.tolist()
    out = {v: {} for v in VARIANTS}
    state = {v: None for v in VARIANTS}
    above_run = 0
    for i, d in enumerate(dates):
        if m[i] is None or np.isnan(m[i]): continue
        base_open = not (s.vs200[i] < 0)
        above_run = above_run + 1 if c[i] > m[i] else 0
        for v, (kind, p) in VARIANTS.items():
            if kind == 'base' or state[v] is None:
                state[v] = base_open
            else:
                if c[i] < m[i]:
                    state[v] = False
                elif not state[v]:
                    if kind == 'band': ok = c[i] >= m[i] * (1 + p / 100)
                    elif kind == 'closes': ok = above_run >= p
                    else: ok = c[i] >= m[i] * (1 + p[0] / 100) or above_run >= p[1]
                    if ok: state[v] = True
            out[v][d] = state[v]
    return out

def earnings_map(window):
    e = {}
    if window in ('dev', 'test'):
        e = json.load(open(W + '/earn_rh_primary.json'))
    else:
        for p in ('earn_rh_long.json',):
            if os.path.exists(W + '/' + p):
                for k, v in json.load(open(W + '/' + p)).items(): e.setdefault(k, set()).update(v)
        e = {k: sorted(v) for k, v in e.items()}
    return e

def soon(session, dates):
    from datetime import date
    win = int(scan.swing_param('gates.earningsWindowDays', 7))
    sd = date.fromisoformat(session)
    for raw in dates or []:
        delta = (date.fromisoformat(raw) - sd).days
        if 0 <= delta <= win: return True
    return False

def official(rows, slots, sectors):
    if slots <= 0: return []
    cap = max(1, int(scan.swing_param('picks.sectorCap', 1)))
    el = sorted(rows, key=lambda r: (-(r.get('swingScore') or 0), r.get('symbol') or ''))
    chosen = []; counts = {}
    for r in el:
        sec = (sectors.get(r['symbol']) or '').strip() or 'Unknown'
        keys = ['sector:' + sec]
        if any(counts.get(k, 0) >= cap for k in keys): continue
        for k in keys: counts[k] = counts.get(k, 0) + 1
        chosen.append(r)
        if len(chosen) >= slots: break
    return chosen

def clustered_ci(trades, sessions, seed=20261218, n=10000):
    if not trades: return [None, None]
    by = {d: [] for d in sessions}
    for t in trades: by.setdefault(t['pickedOn'], []).append(t['r'])
    sums = np.array([sum(by[d]) for d in sessions]); cnt = np.array([len(by[d]) for d in sessions])
    rng = np.random.default_rng(seed); idx = rng.integers(0, len(sessions), size=(n, len(sessions)))
    S = sums[idx].sum(1); C = cnt[idx].sum(1)
    ok = C > 0
    means = S[ok] / C[ok]
    return [round(float(np.percentile(means, 2.5)), 4), round(float(np.percentile(means, 97.5)), 4)]

def quarter(d):
    return d[:4] + 'Q' + str((int(d[5:7]) - 1) // 3 + 1)

def stats(trades, sessions):
    r5 = [t['r'] for t in trades]; r10 = [t['r10'] for t in trades]
    qs = sorted({quarter(d) for d in sessions})
    qpos = 0; qdet = {}
    for q in qs:
        v = [t['r'] for t in trades if quarter(t['pickedOn']) == q]
        qdet[q] = [len(v), round(float(np.mean(v)), 4) if v else None]
        if v and np.mean(v) > 0: qpos += 1
    half = len(sessions) // 2
    h1 = set(sessions[:half]);
    w1 = [t['r'] for t in trades if t['pickedOn'] in h1]; w2 = [t['r'] for t in trades if t['pickedOn'] not in h1]
    return {
        'n': len(trades),
        'expR_005': round(float(np.mean(r5)), 4) if r5 else None,
        'expR_010': round(float(np.mean(r10)), 4) if r10 else None,
        'ci95_day_clustered': clustered_ci(trades, sessions),
        'winRate': round(float(np.mean([x > 0 for x in r5])), 4) if r5 else None,
        'quartersPositive': f'{qpos}/{len(qs)}', 'quarters': qdet,
        'walkForward': {'firstHalf': [len(w1), round(float(np.mean(w1)), 4) if w1 else None],
                        'secondHalf': [len(w2), round(float(np.mean(w2)), 4) if w2 else None]},
        'totalR_005': round(float(np.sum(r5)), 3) if r5 else 0.0,
    }

def main(window):
    start, end = WIN[window]
    cand = pickle.load(open(f'{W}/ckpt/cand_{window}.pkl', 'rb'))
    allow = set(json.load(open(W + '/universe_allow.json')))
    sectors = json.load(open(W + '/sectors.json')) if os.path.exists(W + '/sectors.json') else {}
    earn = earnings_map(window)
    s = spy_frame(); gates = gate_states(s)
    spy = {d: (v2, v5) for d, v2, v5 in zip(s.date, s.vs200, s.vs50)}
    sessions = [d for d in s.date if start <= d <= end]
    series = load_series()
    size = int(scan.swing_param('picks.listSize', 5)); cautious = int(scan.swing_param('picks.cautiousListSize', 2))
    per_day = {}
    for item in cand['rows']:
        day = item['date']
        rows = [r for r in item['rows'] if r['symbol'] in allow]
        rows = [r for r in rows if not soon(day, earn.get(r['symbol']))]
        per_day[day] = rows
    result = {'window': window, 'start': start, 'end': end, 'sessions': len(sessions), 'variants': {},
              'eligibleAfterEarnings': sum(len(per_day.get(d, [])) for d in sessions)}
    trades_all = {}
    for v in VARIANTS:
        picks = []
        gate_open_days = 0
        for day in sessions:
            vs200, vs50 = spy[day]
            if gates[v].get(day):
                gate_open_days += 1
                slots = min(cautious, size) if (vs50 is not None and not np.isnan(vs50) and vs50 < 0) else size
            else:
                slots = 0
            for r in official(per_day.get(day, []), slots, sectors):
                picks.append({'symbol': r['symbol'], 'status': 'open', 'pickedOn': day, 'priceAtPick': r['price'],
                              'entryLow': r['entryLow'], 'entryHigh': r['entryHigh'], 'entryStyle': r['planStyle'] or 'limit',
                              'stop': r['stop'], 'target': r['target']})
        doc = {'picks': [dict(p) for p in picks]}
        bars = {}
        for p in picks:
            S = series[p['symbol']]
            bars[p['symbol']] = S.bars(len(S.dates) - 1, lookback=10**6)
        scan.evaluate_picks(bars, doc, save=False)
        trades = []; outcomes = {}
        for p in doc['picks']:
            outcomes[p.get('outcome') or p.get('status')] = outcomes.get(p.get('outcome') or p.get('status'), 0) + 1
            r5 = rp._trade_r(p, 0.0005)
            if r5 is None: continue
            trades.append({'variant': v, 'symbol': p['symbol'], 'pickedOn': p['pickedOn'], 'filledOn': p.get('filledOn'),
                           'closedOn': p.get('closedOn'), 'outcome': p.get('outcome'), 'fillPrice': p.get('fillPrice'),
                           'stop': p.get('stop'), 'r': r5, 'r10': rp._trade_r(p, 0.001), 'rGross': rp._trade_r(p, 0.0)})
        trades_all[v] = trades
        st = stats(trades, sessions)
        st.update({'officialPicks': len(picks), 'gateOpenSessions': gate_open_days, 'outcomes': outcomes})
        result['variants'][v] = st
    # blocked-trade analysis vs baseline: baseline trades whose signal session is closed under the variant
    base = trades_all['V0_baseline']
    for v in VARIANTS:
        if v == 'V0_baseline': continue
        blocked = [t for t in base if not gates[v].get(t['pickedOn'])]
        kept_keys = {(t['symbol'], t['pickedOn']) for t in trades_all[v]}
        added = [t for t in trades_all[v] if (t['symbol'], t['pickedOn']) not in {(b['symbol'], b['pickedOn']) for b in base}]
        result['variants'][v]['vsBaseline'] = {
            'blockedTrades': len(blocked),
            'blockedMeanR_005': round(float(np.mean([t['r'] for t in blocked])), 4) if blocked else None,
            'blockedTotalR_005': round(float(np.sum([t['r'] for t in blocked])), 3) if blocked else 0.0,
            'blockedWins': sum(t['r'] > 0 for t in blocked),
            'addedTrades': len(added),
            'diffExpR_005': (round(result['variants'][v]['expR_005'] - result['variants']['V0_baseline']['expR_005'], 4)
                             if result['variants'][v]['expR_005'] is not None and result['variants']['V0_baseline']['expR_005'] is not None else None),
        }
    result['gateOpenSessionsByVariant'] = {v: sum(1 for d in sessions if gates[v].get(d)) for v in VARIANTS}
    os.makedirs(W + '/results', exist_ok=True)
    json.dump(result, open(f'{W}/results/summary_{window}.json', 'w'), indent=1, default=lambda o: o.item() if hasattr(o, 'item') else str(o))
    pd.DataFrame([t for v in VARIANTS for t in trades_all[v]]).to_csv(f'{W}/results/trades_{window}.csv', index=False)
    pd.DataFrame([{'date': d, 'spyVs200': spy[d][0], 'spyVs50': spy[d][1], **{v: gates[v].get(d) for v in VARIANTS},
                   'eligible': len(per_day.get(d, []))} for d in sessions]).to_csv(f'{W}/results/sessions_{window}.csv', index=False)
    print(json.dumps({v: {k: result['variants'][v][k] for k in ('n', 'expR_005', 'expR_010', 'ci95_day_clustered', 'quartersPositive', 'officialPicks')} for v in VARIANTS}, indent=0))

if __name__ == '__main__':
    main(sys.argv[1])
