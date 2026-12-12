"""Day-trade gates study runner (pre-registered in PREREGISTRATION-gates-a-2026-12-12.md / -gates-b-). One trades CSV per (study, window).
Reuses gates_sim.py (a copy of study1-sip/sim.py with optional gate switches, defaults = baseline). IEX 1-minute day pickles, coverage >= 85%.
Usage: gates_run.py <A|B> <dev|test>. The test window refuses to run twice (marker file). At most 3 workers. Paper only, not advice."""
import sys, os, glob, pickle
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd
import gates_sim as sim
from datetime import date
from concurrent.futures import ProcessPoolExecutor
INF = 1e9
GATES = {   # gate -> [level1 var, level2 var, level3 var (= the variant, gate removed)]
    'G1_gap_rvol':       [{'min_rvol': 1.5}, {'min_rvol': 1.0}, {'min_rvol': 0.0}],
    'G2_risk_cap':       [{'max_stop_pct': 0.03}, {'max_stop_pct': 0.04}, {'max_stop_pct': INF}],
    'G3_max_positions':  [{'max_trades': 4, 'max_open': 3}, {'max_trades': 5, 'max_open': 4}, {'max_trades': 99, 'max_open': 99}],
    'G4_regime':         [{'regime_level': 1}, {'regime_level': 2}, {'regime_level': 3}],
    'G5_or_width':       [{'or_widths': (0.002, 0.035)}, {'or_widths': (0.001, 0.05)}, {'or_widths': (0.0, INF)}],
    'G6_blackout':       [{'blackout_mode': 'shrink1'}, {'blackout_mode': 'none'}],
    'G7_day_stop':       [{'day_loss_stop_pct': -0.06}, {'day_loss_stop_pct': -0.08}, {'day_loss_stop_pct': -INF}],
}
STUDY = {'A': ['G1_gap_rvol', 'G2_risk_cap', 'G3_max_positions', 'G4_regime', 'G5_or_width'], 'B': ['G6_blackout', 'G7_day_stop']}
WINDOWS = {'dev': (date(2024, 6, 1), date(2025, 6, 30)), 'test': (date(2025, 7, 1), date(2026, 11, 30))}
DATA = '/workspace/dt-backtest/data/days'; MIN_COV = 0.85
OUT = os.environ.get('GT_OUT', '/workspace/gates-work/results')

def configs(study):
    out = [('V0_baseline', {}, (0.0005, 0.0010))]
    for g in STUDY[study]:
        lv = GATES[g]
        for i, v in enumerate(lv, 1):
            out.append((f'{g}@L{i}', v, (0.0005, 0.0010) if i == len(lv) else (0.0005,)))
    return out

def one(args):
    f, study = args
    day = pickle.load(open(f, 'rb')); out = []
    for name, var, costs in configs(study):
        for c in costs:
            tr, _ = sim.run_day(day, var, c, min_cov=MIN_COV)
            for t in tr:
                out.append(dict(variant=name, cost=c, date=str(t['date']), symbol=t['symbol'], side=t['side'], setup=t['setup'],
                                entryEt=t['entryDt'].strftime('%H:%M'), exitEt=t['exitDt'].strftime('%H:%M'), exitReason=t['exitReason'],
                                stopPct=round(100 * t['stopPct'], 3), r=round(t['r'], 4)))
    return str(day['date']), out

if __name__ == '__main__':
    study, win = sys.argv[1], sys.argv[2]; a, b = WINDOWS[win]
    if win == 'test':
        mk = f'{OUT}/.test_ran_{study}'
        assert not os.path.exists(mk), 'test window already run for this study'; open(mk, 'w').write('ran')
    files = sorted(f for f in glob.glob(DATA + '/*.pkl') if a <= date.fromisoformat(os.path.basename(f)[:10]) <= b)
    rows, sessions = [], []
    with ProcessPoolExecutor(3) as ex:
        for d, o in ex.map(one, [(f, study) for f in files], chunksize=4):
            sessions.append(d); rows += o
    pd.DataFrame(rows).to_csv(f'{OUT}/trades_{study}_{win}.csv', index=False)
    pd.Series(sessions).to_csv(f'{OUT}/sessions_{study}_{win}.csv', index=False, header=['date'])
    print(study, win, 'sessions', len(sessions), 'rows', len(rows))
