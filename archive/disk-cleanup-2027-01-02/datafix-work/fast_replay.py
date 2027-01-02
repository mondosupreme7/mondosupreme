"""Faster before/after swing replay for the adjustment fix. Same inputs, same production functions, same results
as datafix_replay.py; only the scheduling changes:
  - the merged series for each adjustment is built once and cached as pickle (same combine_daily output);
  - the earnings calendar and Yahoo chart earnings dates are cached once;
  - sessions are independent in replay_sessions (each rebuilds from bars on or before that close), so they run in
    parallel worker processes, each calling replay_sessions on a chunk; results are merged in session order.
    python3 fast_replay.py [sessions] [as_of] [workers]"""
import importlib.util, json, os, pickle, sys, time
from datetime import date, datetime, timedelta
from multiprocessing import Pool

sys.path.insert(0, '/workspace/datafix-pr/scripts')
import alpaca_data
spec = importlib.util.spec_from_file_location('replay', '/workspace/datafix-pr/scripts/replay-swing-scan.py')
rp = importlib.util.module_from_spec(spec); spec.loader.exec_module(rp)
scan = rp.scan
N = int(sys.argv[1]) if len(sys.argv) > 1 else 250
AS_OF = date.fromisoformat(sys.argv[2]) if len(sys.argv) > 2 else date(2026, 12, 3)
WORKERS = int(sys.argv[3]) if len(sys.argv) > 3 else 6
CACHE = 'cache'; os.makedirs(CACHE, exist_ok=True)
sessions = rp.recent_sessions(datetime(AS_OF.year, AS_OF.month, AS_OF.day, 20, 0, tzinfo=rp.EASTERN), N)
u = json.load(open('/workspace/datafix-pr/scripts/universe.json'))['symbols']
symbols = ['SPY'] + [s for s in u if s not in ('RCL', 'SPY')]
day = alpaca_data.eastern_session_day


def yahoo_cached():
    p = f'{CACHE}/yahoo.pkl'
    if os.path.exists(p):
        return pickle.load(open(p, 'rb'))
    Y = {}
    for s in symbols:
        try:
            res = json.load(open(f'yahoo/{s}.json'))['chart']['result'][0]
        except Exception:
            continue
        if not isinstance(res, dict):
            continue
        q = ((res.get('indicators') or {}).get('quote') or [{}])[0]
        bars = []
        for i, t in enumerate(res.get('timestamp') or []):
            try:
                b = {k: float(q[n][i]) for k, n in (('open', 'open'), ('high', 'high'), ('low', 'low'), ('close', 'close'))}
                v = float(q['volume'][i] or 0)
            except (TypeError, ValueError, IndexError, KeyError):
                continue
            if min(b.values()) <= 0 or v < 0:
                continue
            b.update(time=int(t), volume=v); bars.append(b)
        Y[s] = (bars, rp._earn_dates(res))
    pickle.dump(Y, open(p, 'wb'))
    return Y


def merged_cached(adj, Y):
    p = f'{CACHE}/merged_{adj}.pkl'
    if os.path.exists(p):
        return pickle.load(open(p, 'rb'))
    A = json.load(open(f'alp_{adj}.json'))
    merged = {}; unmatched = total = 0; mixed_syms = set(); gap = 0
    for s in symbols:
        if s not in Y:
            continue   # live scan fails closed when Yahoo fails (price_only is off)
        yb = Y[s][0]
        al = [b for b in (alpaca_data.stock_bar(x) for x in A.get(alpaca_data.to_alpaca_equity(s)) or []) if b]
        try:
            m = alpaca_data.combine_daily(yb, al, price_only=False, min_bars=60)
        except RuntimeError:
            continue
        merged[s] = m
        abyday = {day(b['time']): b['close'] for b in al if b.get('close')}
        for b in yb:
            d = day(b['time']); total += 1
            if d in abyday:
                gap += abs(abyday[d] / b['close'] - 1) > 0.001
            else:
                unmatched += 1; mixed_syms.add(s)
    out = (merged, dict(sessions=total, sessionsKeepingYahooClose=unmatched, symbolsWithYahooKeptSession=len(mixed_syms),
                        sessionsWhereAlpacaCloseDiffersFromYahooOver0p1pct=gap))
    pickle.dump(out, open(p, 'wb'))
    return out


def earnings_cached(Y):
    p = f'{CACHE}/earn_{sessions[0]}_{sessions[-1]}.pkl'
    if os.path.exists(p):
        return pickle.load(open(p, 'rb'))
    window = int(scan.swing_param("gates.earningsWindowDays", 7))
    cal = rp.fetch_earnings_calendar(sessions[0], sessions[-1] + timedelta(days=window))
    earn = {k: list(v) for k, v in cal.items()}
    for s in symbols:
        if s in Y:
            earn[s] = sorted(set(earn.get(s, []) + Y[s][1]))
    pickle.dump((earn, len(cal)), open(p, 'wb'))
    return earn, len(cal)


def chunk_run(args):
    path, chunk = args
    merged, _ = pickle.load(open(path, 'rb'))
    earn = pickle.load(open(f'{CACHE}/earn_{sessions[0]}_{sessions[-1]}.pkl', 'rb'))[0]
    spy = merged.pop('SPY', [])
    return rp.replay_sessions(chunk, merged, earn, {}, spy)


def merge_reports(parts):
    """Combine per-chunk replay_sessions outputs exactly as one sequential run would."""
    per_session = [x for p in parts for x in p['perSession']]
    all_trades = [t for p in parts for t in p['trades']]
    funnel_totals = {}
    for item in per_session:
        for k, v in item['funnel'].items():
            funnel_totals[k] = funnel_totals.get(k, 0) + v
    official = sum(x['official'] for x in per_session)
    filled = sum(x['filled'] for x in per_session)
    decided = filled + sum(x['neverFilled'] for x in per_session)
    return dict(regimeClosedDays=[d for p in parts for d in p['regimeClosedDays']], funnelTotals=funnel_totals,
                official=official, filled=filled, fillRate=round(filled / decided, 4) if decided else None,
                perSession=per_session, trades=all_trades,
                r=rp.measure.bootstrap_mean_ci([t['r'] for t in all_trades]))


def picks_by_session(report):
    return report


if __name__ == '__main__':
    t0 = time.time()
    Y = yahoo_cached()
    earn, ncal = earnings_cached(Y)
    print('earnings calendar symbols', ncal, 'loaded', round(time.time() - t0), 's', flush=True)
    runs, mixed, reports = {}, {}, {}
    for label, adj in (('before_adjustment_all', 'all'), ('after_adjustment_split', 'split')):
        path = f'{CACHE}/merged_{adj}.pkl'
        merged, mixed[label] = merged_cached(adj, Y)
        k = max(1, len(sessions) // (WORKERS * 3))
        chunks = [sessions[i:i + k] for i in range(0, len(sessions), k)]
        with Pool(WORKERS) as pool:
            parts = pool.map(chunk_run, [(path, c) for c in chunks])
        r = merge_reports(parts)
        reports[label] = r
        runs[label] = dict(symbols=len(merged) - ('SPY' in merged), official=r['official'], filled=r['filled'], fillRate=r['fillRate'],
                           closedWithR=r['r'].get('count'), meanR=r['r'].get('meanR'), ci95=r['r'].get('ci95'), funnel=r['funnelTotals'],
                           trades=r['trades'], regimeClosedDays=r['regimeClosedDays'],
                           officialBySession={x['date']: x['official'] for x in r['perSession']})
        print(label, {k2: v for k2, v in runs[label].items() if k2 not in ('trades', 'officialBySession')}, round(time.time() - t0), 's', flush=True)
    tb = {(t['symbol'], t['pickedOn'], t.get('filledOn'), t.get('closedOn'), t['r']) for t in runs['before_adjustment_all']['trades']}
    ta = {(t['symbol'], t['pickedOn'], t.get('filledOn'), t.get('closedOn'), t['r']) for t in runs['after_adjustment_split']['trades']}
    out = dict(sessions=len(sessions), start=sessions[0].isoformat(), end=sessions[-1].isoformat(), workers=WORKERS,
               runs=runs, mixed=mixed, tradesOnlyBefore=sorted(map(list, tb - ta)), tradesOnlyAfter=sorted(map(list, ta - tb)))
    json.dump(out, open(f'fast_replay_{N}.json', 'w'), indent=1, default=str)
    print('done', round(time.time() - t0), 's', flush=True)
