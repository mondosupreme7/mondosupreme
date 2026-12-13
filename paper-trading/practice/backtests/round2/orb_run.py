"""ORB-shorts-only study runner (PREREGISTRATION-orb-shorts-2026-12-12.md). Usage: orb_run.py <iex|sip> <dev|test>. Test refuses to run twice. 3 workers. Paper only."""
import sys, os, glob, pickle
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd, orb_sim as sim
from datetime import date
from concurrent.futures import ProcessPoolExecutor
DATA = {'iex': '/workspace/dt-backtest/data/days', 'sip': '/workspace/dt-backtest/data/days_sip'}
OUT = os.environ.get('OB_OUT', '/workspace/s3-work/results')
WINDOWS = {'dev': (date(2024, 6, 1), date(2025, 6, 30)), 'test': (date(2025, 7, 1), date(2026, 11, 30))}
O = {'orb_shorts_only': True}
# name -> (var, costs)
CFG = {'V0_baseline': ({}, (0.0005, 0.001)), 'V1_orb_shorts_only': (O, (0.0005, 0.001)),
       'V2_orb_shorts_only_no_target': (dict(O, orb_no_target=True), (0.0005, 0.001)),
       'V3_orb_shorts_only_cap5': (dict(O, max_trades=5, max_open=3), (0.0005, 0.001)),
       'N_target15': (dict(O, target_r=1.5), (0.0005,)), 'N_target25': (dict(O, target_r=2.5), (0.0005,)),
       'N_cap4': (dict(O, max_trades=4, max_open=3), (0.0005,)),
       'N_notarget_cap4': (dict(O, orb_no_target=True, max_trades=4, max_open=3), (0.0005,)),
       'N_notarget_cap5': (dict(O, orb_no_target=True, max_trades=5, max_open=3), (0.0005,)),
       'N_t15_cap4': (dict(O, target_r=1.5, max_trades=4, max_open=3), (0.0005,)), 'N_t15_cap5': (dict(O, target_r=1.5, max_trades=5, max_open=3), (0.0005,)),
       'N_t25_cap4': (dict(O, target_r=2.5, max_trades=4, max_open=3), (0.0005,)), 'N_t25_cap5': (dict(O, target_r=2.5, max_trades=5, max_open=3), (0.0005,))}

def one(f):
    day = pickle.load(open(f, 'rb')); out = []
    for name, (var, costs) in CFG.items():
        for c in costs:
            tr, _ = sim.run_day(day, var, c, min_cov=0.85)
            for t in tr:
                out.append(dict(variant=name, cost=c, date=str(t['date']), symbol=t['symbol'], side=t['side'], setup=t['setup'], r=round(t['r'], 4)))
    return str(day['date']), out

if __name__ == '__main__':
    src, win = sys.argv[1], sys.argv[2]; a, b = WINDOWS[win]
    if win == 'test':
        mk = f'{OUT}/.test_ran_orb_{src}'
        assert not os.path.exists(mk), 'test already run'; open(mk, 'w').write('ran')
    files = sorted(f for f in glob.glob(DATA[src] + '/*.pkl') if a <= date.fromisoformat(os.path.basename(f)[:10]) <= b)
    rows, sess = [], []
    with ProcessPoolExecutor(3) as ex:
        for d, o in ex.map(one, files, chunksize=4): sess.append(d); rows += o
    pd.DataFrame(rows).to_csv(f'{OUT}/trades_orb_{src}_{win}.csv', index=False)
    pd.Series(sess).to_csv(f'{OUT}/sessions_orb_{src}_{win}.csv', index=False, header=['date'])
    print(src, win, 'sessions', len(sess), 'rows', len(rows))
