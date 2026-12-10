"""V6: last-half-hour intraday momentum on SPY/QQQ/IWM (IEX 1-min bars; prior close from SIP daily). Paper only."""
import numpy as np, pandas as pd
from datetime import date
import s4lib as L
M = pd.read_pickle(f'{L.STUDY}/min_iex_3etf.pkl')
M['et'] = pd.to_datetime(M.t, utc=True).dt.tz_convert('America/New_York')
M['d'] = M.et.dt.date; M['hm'] = M.et.dt.hour * 100 + M.et.dt.minute
M = M[(M.hm >= 930) & (M.hm <= 1559)]
pc = L.c0[['SPY', 'QQQ', 'IWM']].shift(1)   # prior SIP close
def build(win):
    a, b = L.W[win]; rows = []
    for (s, d), g in M[(M.d >= a) & (M.d <= b)].groupby(['sym', 'd']):
        g = g.set_index('hm')
        if 1530 not in g.index or 1000 not in g.index and 959 not in g.index or g.index.max() < 1555 or 1530 not in g.index: continue
        if g.index.max() < 1555: continue
        p = pc.loc[d, s] if d in pc.index else np.nan
        if np.isnan(p): continue
        r1 = g.loc[959, 'c'] / p - 1 if 959 in g.index else np.nan
        if np.isnan(r1): continue
        tail = g.loc[1530:1559]
        rows.append(dict(sym=s, d=d, r1=r1, ent=g.loc[1530, 'o'], bars=tail))
    return rows
def run(win, cost, thr=0.0, stop=0.003, rows=None):
    rows = rows or build(win); tr = []
    for r in rows:
        if abs(r['r1']) < thr or r['r1'] == 0: continue
        side = 1 if r['r1'] > 0 else -1; raw = r['ent']; fill = raw * (1 + side * cost); st = raw * (1 - side * stop); risk = abs(fill - st)
        ex = None; why = 'close'
        for _, b in r['bars'].iterrows():
            if side > 0 and b.l <= st: ex, why = st, 'stop'; break
            if side < 0 and b.h >= st: ex, why = st, 'stop'; break
        if ex is None: ex = r['bars'].iloc[-1].c
        exf = ex * (1 - side * cost)
        tr.append(dict(entry_date=str(r['d']), exit_date=str(r['d']), symbol=r['sym'], side=side, entry=fill, stop=st, exit=exf, exitReason=why, hold=1, r=side * (exf - fill) / risk))
    return pd.DataFrame(tr)
if __name__ == '__main__':
    import sys
    rows = build('dev'); print('dev rows', len(rows))
    out = open(f'{L.STUDY}/dev_grid_log.txt', 'a')
    # descriptive (no stops/costs): mean last-30min return aligned with sign of first-30min return
    d = pd.DataFrame([dict(sym=r['sym'], r1=r['r1'], last=r['bars'].iloc[-1].c / r['ent'] - 1) for r in rows]); d['al'] = np.sign(d.r1) * d['last']
    line = f"V6 DESC dev n={len(d)} mean aligned last-30m ret={100*d.al.mean():+.4f}% (cost round trip 0.10%) hit={100*(d.al>0).mean():.1f}%"; print(line); out.write(line + '\n')
    for kw in [dict(), dict(thr=0.002), dict(thr=0.004), dict(stop=0.002), dict(stop=0.005)]:
        t5 = run('dev', 0.0005, rows=rows, **kw); t10 = run('dev', 0.0010, rows=rows, **kw)
        line = f"V6 {kw} n={len(t5)} exp5={t5.r.mean():+.3f} exp10={t10.r.mean():+.3f} win={100*(t5.r>0).mean():.0f}%"; print(line); out.write(line + '\n')
