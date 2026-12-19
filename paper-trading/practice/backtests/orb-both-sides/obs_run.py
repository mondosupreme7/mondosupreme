"""Run the ORB both-sides study on one window. Usage: obs_run.py <dev|test> <sip|iex> [procs<=3]
Paper only, not advice. Reads the frozen candidate list (events_all.csv from the catalyst study, box copy; sha256 in the
pre-registration). The test window needs OBS_TEST_OK=1 and runs once per source (a marker file blocks a second run).
Per-day checkpoints in OUT/parts_<src>_<w>/ so an interrupted run resumes."""
import sys, os, csv, pickle, glob, json, time, hashlib
from concurrent.futures import ProcessPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
WIN = {'dev': ('2024-06-03', '2025-06-30'), 'test': ('2025-07-01', '2026-11-30')}
DAYS = {'sip': '/workspace/dt-backtest/data/days_sip', 'iex': '/workspace/dt-backtest/data/days'}
UNIVERSE = '/workspace/catalyst-study/repo/paper-trading/practice/backtests/catalyst-events/events_all.csv'
UNIVERSE_SHA = '7e129d20d3b99ff920f578bf1eff657e50235361c6ca47b90ad0c256176e8cb5'
OUT = os.environ.get('OBS_OUT', '/workspace/orb-both-sides/work/results')
MIN_COV = 0.85
VARS = {'V0': None, 'V1': 'skip1', 'V2': 'close1', 'V3': 'skipfb', 'V4': 'closefb', 'V5': 'skip5'}
COSTS = [0.0005, 0.001]
TARGETS = [2.0, 1.5, 2.5]      # 1.5 / 2.5 are neighbor checks at 0.05% only

def work(args):
    f, evs, src = args
    import obs_sim as S
    day = pickle.load(open(f, 'rb'))
    cand = {c['symbol']: c for c in day['candidates']}
    rows, cases, skipped = [], [], []
    for e in evs:
        t = e['ticker']; n = cand.get(t)
        if n is None or t not in day['bars']:
            skipped.append((e['date'], t, 'not in %s candidates/bars' % src)); continue
        if n['coverage'] < MIN_COV:
            skipped.append((e['date'], t, 'coverage<0.85')); continue
        for vn, mode in VARS.items():
            for tg in TARGETS:
                for c in COSTS:
                    if tg != 2.0 and c != 0.0005: continue
                    closed, _, info = S.run_event(day, n, {'both': mode, 'target_r': tg}, c)
                    if vn == 'V0' and tg == 2.0 and c == 0.0005:
                        cases.append(dict(date=e['date'], ticker=t, catalyst_type=e['catalyst_type'], gap_pct=e['gap_pct'],
                                          or_ok=info['or_ok'], first_min_both=info['first_min_both'],
                                          first_break_both=info['first_break_both'], first5_both=info['first5_both'],
                                          first_break_is_first_min=info.get('first_break_is_first_min', False),
                                          base_setup=closed[0]['setup'] if closed else '', base_side=closed[0]['side'] if closed else '',
                                          base_entry_et=closed[0]['entryDt'].strftime('%H:%M') if closed else ''))
                    for x in closed:
                        rows.append(dict(variant=vn, date=str(x['date']), ticker=x['symbol'], catalyst_type=e['catalyst_type'],
                                         gap_pct=e['gap_pct'], target=str(tg), cost=c, side=x['side'], setup=x['setup'],
                                         entry_et=x['entryDt'].strftime('%H:%M'), entry=round(x['entry'], 4), stop=x['plannedStop'],
                                         exit=round(x['exit'], 4), exit_reason=x['exitReason'], stop_pct=round(x['stopPct'], 5), r=round(x['r'], 5)))
    return str(day['date']), rows, cases, skipped

def main():
    w, src = sys.argv[1], sys.argv[2]; procs = min(int(sys.argv[3]) if len(sys.argv) > 3 else 3, 3)
    os.makedirs(OUT, exist_ok=True)
    sha = hashlib.sha256(open(UNIVERSE, 'rb').read()).hexdigest()
    if sha != UNIVERSE_SHA: sys.exit('universe file changed: ' + sha)
    if w == 'test':
        mk = f'{OUT}/.test_ran_{src}'
        if os.environ.get('OBS_TEST_OK') != '1' or os.path.exists(mk): sys.exit('test window locked (needs OBS_TEST_OK=1, runs once)')
        open(mk, 'w').write(time.strftime('%Y-%m-%d %H:%M:%S'))
    a, b = WIN[w]
    ev = {}
    for e in csv.DictReader(open(UNIVERSE)):
        if a <= e['date'] <= b: ev.setdefault(e['date'], []).append(e)
    files = [f for f in sorted(glob.glob(DAYS[src] + '/*.pkl')) if a <= os.path.basename(f)[:10] <= b]
    sessions = [os.path.basename(f)[:10] for f in files]
    jobs = [(f, ev.get(os.path.basename(f)[:10], []), src) for f in files if ev.get(os.path.basename(f)[:10])]
    t0 = time.time()
    P = f'{OUT}/parts_{src}_{w}'; os.makedirs(P, exist_ok=True)
    todo = [j for j in jobs if not os.path.exists(f'{P}/{j[0].split("/")[-1][:10]}.json')]
    with ProcessPoolExecutor(procs) as ex:
        for k, (d, rows, cs, sk) in enumerate(ex.map(work, todo, chunksize=2)):
            json.dump(dict(rows=rows, cases=cs, skipped=sk), open(f'{P}/{d}.json.tmp', 'w')); os.replace(f'{P}/{d}.json.tmp', f'{P}/{d}.json')
            if k % 25 == 0: print(k, len(todo), d, round(time.time() - t0), flush=True)
    allrows, allcases, allskip = [], [], []
    for j in jobs:
        x = json.load(open(f'{P}/{j[0].split("/")[-1][:10]}.json')); allrows += x['rows']; allcases += x['cases']; allskip += [tuple(v) for v in x['skipped']]
    cols = ['variant', 'date', 'ticker', 'catalyst_type', 'gap_pct', 'target', 'cost', 'side', 'setup', 'entry_et', 'entry', 'stop', 'exit', 'exit_reason', 'stop_pct', 'r']
    with open(f'{OUT}/trades_{src}_{w}.csv', 'w') as fh:
        wr = csv.DictWriter(fh, fieldnames=cols); wr.writeheader(); wr.writerows(allrows)
    with open(f'{OUT}/cases_{src}_{w}.csv', 'w') as fh:
        wr = csv.DictWriter(fh, fieldnames=list(allcases[0].keys())); wr.writeheader(); wr.writerows(allcases)
    json.dump(dict(sessions=sessions, nCandidates=sum(len(v) for v in ev.values()), skipped=allskip), open(f'{OUT}/sessions_{src}_{w}.json', 'w'))
    print('done', len(allrows), 'cases', len(allcases), 'skipped', len(allskip), round(time.time() - t0), flush=True)
if __name__ == '__main__': main()
