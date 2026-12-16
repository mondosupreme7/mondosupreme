"""Run the catalyst event study on one window. Usage: cat_run.py <dev|test> <sip|iex> [procs<=3]
Paper only, not advice. Reads the frozen events.csv; never changes it. The test window needs CAT_TEST_OK=1 and runs once
per source (a marker file blocks a second run)."""
import sys, os, csv, pickle, glob, json, time
from concurrent.futures import ProcessPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
WIN = {'dev': ('2024-06-03', '2025-06-30'), 'test': ('2025-07-01', '2026-11-30')}
DAYS = {'sip': '/workspace/dt-backtest/data/days_sip', 'iex': '/workspace/dt-backtest/data/days'}
OUT = os.environ.get('CAT_OUT', '/workspace/catalyst-study/work/results')
MIN_COV = 0.85
FILTERS = {'shorts': [('short', 'ORB'), ('short', 'VWAP rejection')], 'vwaprej': [('short', 'VWAP rejection')],
           'orb': [('long', 'ORB'), ('short', 'ORB')], 'all': None}
TARGETS = {'sip': [None, 1.5, 2.0, 2.5], 'iex': [2.0]}
COSTS = [0.0005, 0.001]

def work(args):
    f, evs, src = args
    import cat_sim as S
    day = pickle.load(open(f, 'rb'))
    cand = {c['symbol']: c for c in day['candidates']}
    rows, skipped = [], []
    for e in evs:
        n = cand.get(e['ticker'])
        if n is None or e['ticker'] not in day['bars']:
            skipped.append((e['date'], e['ticker'], 'not in %s candidates/bars' % src)); continue
        if n['coverage'] < MIN_COV:
            skipped.append((e['date'], e['ticker'], 'coverage<0.85')); continue
        for fn, only in FILTERS.items():
            for tg in TARGETS[src]:
                for c in COSTS:
                    closed, _ = S.run_event(day, n, {'only': only, 'target_r': tg}, c)
                    for t in closed:
                        rows.append(dict(date=str(t['date']), ticker=t['symbol'], catalyst_type=e['catalyst_type'], direction=e['direction'],
                                         gap_pct=e['gap_pct'], filt=fn, target='none' if tg is None else str(tg), cost=c, side=t['side'], setup=t['setup'],
                                         entry_et=t['entryDt'].strftime('%H:%M'), entry=round(t['entry'], 4), stop=t['plannedStop'], exit=round(t['exit'], 4),
                                         exit_reason=t['exitReason'], stop_pct=round(t['stopPct'], 5), r=round(t['r'], 5)))
    return str(day['date']), rows, skipped

def main():
    w, src = sys.argv[1], sys.argv[2]; procs = min(int(sys.argv[3]) if len(sys.argv) > 3 else 3, 3)
    os.makedirs(OUT, exist_ok=True)
    if w == 'test':
        mk = f'{OUT}/.test_ran_{src}'
        if os.environ.get('CAT_TEST_OK') != '1' or os.path.exists(mk): sys.exit('test window locked (needs CAT_TEST_OK=1, runs once)')
        open(mk, 'w').write(time.strftime('%Y-%m-%d %H:%M:%S'))
    a, b = WIN[w]
    ev = {}
    for e in csv.DictReader(open(os.path.join(HERE, 'events.csv'))):
        if a <= e['date'] <= b: ev.setdefault(e['date'], []).append(e)
    files = [f for f in sorted(glob.glob(DAYS[src] + '/*.pkl')) if a <= os.path.basename(f)[:10] <= b]
    sessions = [os.path.basename(f)[:10] for f in files]
    jobs = [(f, ev.get(os.path.basename(f)[:10], []), src) for f in files if ev.get(os.path.basename(f)[:10])]
    allrows, allskip = [], []
    t0 = time.time()
    P = f'{OUT}/parts_{src}_{w}'; os.makedirs(P, exist_ok=True)   # per-day checkpoints; a restart skips finished days
    todo = [j for j in jobs if not os.path.exists(f'{P}/{os.path.basename(j[0])[:10]}.json')]
    with ProcessPoolExecutor(procs) as ex:
        for k, (d, rows, sk) in enumerate(ex.map(work, todo, chunksize=2)):
            json.dump(dict(rows=rows, skipped=sk), open(f'{P}/{d}.json.tmp', 'w')); os.replace(f'{P}/{d}.json.tmp', f'{P}/{d}.json')
            if k % 25 == 0: print(k, len(todo), d, round(time.time() - t0), flush=True)
    for j in jobs:
        x = json.load(open(f'{P}/{os.path.basename(j[0])[:10]}.json')); allrows += x['rows']; allskip += [tuple(v) for v in x['skipped']]
    cols = ['date', 'ticker', 'catalyst_type', 'direction', 'gap_pct', 'filt', 'target', 'cost', 'side', 'setup', 'entry_et', 'entry', 'stop', 'exit', 'exit_reason', 'stop_pct', 'r']
    with open(f'{OUT}/trades_{src}_{w}.csv', 'w') as fh:
        wr = csv.DictWriter(fh, fieldnames=cols); wr.writeheader(); wr.writerows(allrows)
    json.dump(dict(sessions=sessions, nEvents=sum(len(v) for v in ev.values()), skipped=allskip), open(f'{OUT}/sessions_{src}_{w}.json', 'w'))
    print('done', len(allrows), 'skipped', len(allskip), flush=True)
if __name__ == '__main__': main()
