"""Point-in-time swing scan replay (paper only). Stage 1: for every session, run the live scan functions on the
prefiltered names (necessary conditions for swing eligibility, validated against the full scan) and record every
swing-eligible row, with the earnings flag NOT applied yet. Checkpoints to disk."""
import sys, os, json, pickle, importlib.util, time
sys.path.insert(0, '/workspace/swing-gate-reopen/work')
from series import load_series
REPO = '/workspace/swing-gate-reopen/repo'
sys.path.insert(0, REPO + '/scripts')
spec = importlib.util.spec_from_file_location('scan', REPO + '/scripts/update-oversold-stocks.py')
scan = importlib.util.module_from_spec(spec); spec.loader.exec_module(scan)
OUT = '/workspace/swing-gate-reopen/work/ckpt'; os.makedirs(OUT, exist_ok=True)

def main(start, end, tag):
    series = load_series()
    sessions = [d for d in series['SPY'].dates if start <= d <= end]
    min_bars = int(scan.swing_param('liquidity.minBars', 60))
    ck = os.path.join(OUT, f'cand_{tag}.pkl')
    rows_out = []; done = set()
    if os.path.exists(ck):
        prev = pickle.load(open(ck, 'rb')); rows_out = prev['rows']; done = set(prev['done'])
    t0 = time.time()
    for k, day in enumerate(sessions):
        if day in done: continue
        rows = []; ncand = 0
        for s, S in series.items():
            if s in scan.EXCLUDE or s == 'SPY': continue
            i = S.pos.get(day)
            if i is None or i + 1 < min_bars: continue
            if not (S.cand[i] and S.vr[i]): continue
            ncand += 1
            try:
                row = scan.analyze(s, S.bars(i), s, 'NYSE')
            except (RuntimeError, ZeroDivisionError, ValueError, KeyError, IndexError):
                continue
            row.pop('series', None); row.pop('why', None); row.pop('chips', None)
            row['flags'] = scan.build_flags(row, {})
            scan.finalize_swing(row)
            if row.get('swingEligible') and not scan.blocked_from_swing_book(row):
                rows.append({k2: row.get(k2) for k2 in ('symbol', 'price', 'entryLow', 'entryHigh', 'planStyle', 'stop', 'target',
                                                        'rewardRisk', 'swingScore', 'swingSignals', 'avgDollarVolume')})
        rows_out.append({'date': day, 'rows': rows, 'cand': ncand})
        done.add(day)
        if k % 25 == 0:
            pickle.dump({'rows': rows_out, 'done': sorted(done)}, open(ck + '.tmp', 'wb')); os.replace(ck + '.tmp', ck)
            print(tag, day, k, len(sessions), 'cand', ncand, 'eligible', len(rows), 'elapsed', round(time.time() - t0), flush=True)
    pickle.dump({'rows': rows_out, 'done': sorted(done)}, open(ck + '.tmp', 'wb')); os.replace(ck + '.tmp', ck)
    print(tag, 'done', len(sessions), round(time.time() - t0), flush=True)

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], sys.argv[3])
