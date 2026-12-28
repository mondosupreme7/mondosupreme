"""Point-in-time day-trade watchlists per session, 2016-2026, from Alpaca SIP (data only, no orders).
Adapted from /workspace/dt-backtest/scripts/prep_days_sip.py (study 1 SIP prep), same logic:
universe/ADV/gap/Rule 201/SPY 20-day from SIP daily; engine RVOL = max(premarket, first-5-min) vs prior 9 sessions;
SIP 1-minute regular-session bars for every gap+RVOL candidate and SPY. Rules from baseline dtlib.R (1b6ec30).
Usage: prep_days.py START END [feed]"""
import sys, os, json, pickle, re
sys.path.insert(0, '/workspace/dt-backtest/scripts'); sys.path.insert(0, '/workspace/pr389-guardrails/engine_base')
import alp, dtlib as D
import pandas as pd
from datetime import datetime, date, time as dtime
from zoneinfo import ZoneInfo
from concurrent.futures import ThreadPoolExecutor
ET = ZoneInfo('America/New_York'); UTC = ZoneInfo('UTC')
R = D.R
FEED = sys.argv[3] if len(sys.argv) > 3 else 'sip'
alp.CACHE = '/workspace/pr389-guardrails/scratch/cache'; os.makedirs(alp.CACHE, exist_ok=True)
OUT = f'/workspace/pr389-guardrails/scratch/days_{FEED}'; os.makedirs(OUT, exist_ok=True)
START = date.fromisoformat(sys.argv[1]); END = date.fromisoformat(sys.argv[2])
df = pd.read_pickle('/workspace/pr389-guardrails/scratch/daily_sip_long.pkl')
df['date'] = pd.to_datetime(df['date']).dt.date
assets = {x['symbol']: x for x in json.load(open('/workspace/pr389-guardrails/scratch/assets.json'))}
BADNAME = re.compile(r'\b(warrants?|units?|rights?)\b', re.I)
sessions = sorted(df[df.sym == 'SPY'].date.unique())
sidx = {d: i for i, d in enumerate(sessions)}
run_days = [d for d in sessions if START <= d <= END]
print('sessions', len(run_days), run_days[0], run_days[-1], flush=True)
close = df.pivot(index='date', columns='sym', values='c').reindex(sessions)
opn = df.pivot(index='date', columns='sym', values='o').reindex(sessions)
low = df.pivot(index='date', columns='sym', values='l').reindex(sessions)
vol = df.pivot(index='date', columns='sym', values='v').reindex(sessions)
adv_sh = vol.shift(1).rolling(63, min_periods=40).mean()
prevc = close.shift(1); pprevc = close.shift(2); prevlow = low.shift(1)
gap = (opn / prevc - 1) * 100
advusd = adv_sh * prevc
spy_c = close['SPY']; spy_sma20 = spy_c.rolling(20).mean()
def okname(s):
    a = assets.get(s, {}); nm = a.get('name') or ''
    return not D.is_leveraged(s, nm) and not BADNAME.search(nm)
names_ok = {s: okname(s) for s in close.columns}
cands = {}
for d in run_days:
    g = gap.loc[d]; m = (g.abs() >= R['min_gap_pct']) & (prevc.loc[d] >= R['min_price']) & (advusd.loc[d] >= R['min_adv_usd'])
    cands[d] = [s for s in g[m].index if names_ok.get(s)]
n_c = sum(len(v) for v in cands.values()); print('gap+price+ADV candidates', n_c, 'avg/day', round(n_c / max(1, len(run_days)), 1), flush=True)
def utc(d, h, m):
    return datetime.combine(d, dtime(h, m), ET).astimezone(UTC).strftime('%Y-%m-%dT%H:%M:%SZ')
need = {}
for d, ss in cands.items():
    i = sidx[d]
    for k in range(0, 10):
        if i - k < 0: continue
        need.setdefault(sessions[i - k], set()).update(ss)
import hashlib
def pm_fetch(D_):
    ss = sorted(need[D_]); res = {}
    for j in range(0, len(ss), 150):
        b = ss[j:j + 150]
        o = alp.bars_multi(b, '5Min', utc(D_, 4, 0), utc(D_, 9, 34), feed=FEED, cache_key=f'{FEED}_pm5L_{D_}_' + hashlib.md5(','.join(b).encode()).hexdigest()[:10])
        for s, bars in o.items():
            pm = 0; orv = 0
            for x in bars:
                t = datetime.fromisoformat(x['t'].replace('Z', '+00:00')).astimezone(ET)
                if t.time() < dtime(9, 30): pm += x['v']
                elif t.time() == dtime(9, 30): orv += x['v']
            res[s] = (pm, orv)
    return D_, res
pmv = {}
with ThreadPoolExecutor(2) as ex:
    for k, (D_, res) in enumerate(ex.map(pm_fetch, sorted(need))):
        pmv[D_] = res
        if k % 100 == 0: print('pm5', k, len(need), flush=True)
def m1_fetch(d, ss):
    o = {}
    for j in range(0, len(ss), 40):
        b = ss[j:j + 40]
        o.update(alp.bars_multi(b, '1Min', utc(d, 9, 30), utc(d, 16, 0), feed=FEED, cache_key=f'{FEED}_m1L_{d}_' + hashlib.md5(','.join(b).encode()).hexdigest()[:10]))
    return o
EARLY = {'2016-11-25', '2017-07-03', '2017-11-24', '2018-07-03', '2018-11-23', '2018-12-24', '2019-07-03', '2019-11-29',
         '2019-12-24', '2020-11-27', '2020-12-24', '2021-11-26', '2022-11-25', '2023-07-03', '2023-11-24',
         '2024-07-03', '2024-11-29', '2024-12-24', '2025-07-03', '2025-11-28', '2025-12-24', '2026-11-27'}
def build(d):
    i = sidx[d]; prior = [sessions[i - k] for k in range(1, 10) if i - k >= 0]
    rows = []
    for s in cands[d]:
        pm, orv = pmv.get(d, {}).get(s, (0, 0))
        ph = [pmv.get(p, {}).get(s, (0, 0)) for p in prior]
        pm_avg = sum(x[0] for x in ph) / len(ph) if ph else 0
        or_avg = sum(x[1] for x in ph) / len(ph) if ph else 0
        pm_r = pm / pm_avg if pm_avg else None; or_r = orv / or_avg if or_avg else None
        rv = max([x for x in (pm_r, or_r) if x is not None], default=None)
        if rv is None or rv < R['min_rvol']: continue
        pc = float(prevc.loc[d, s])
        rows.append(dict(symbol=s, gapPct=round(float(gap.loc[d, s]), 2), rvol=round(rv, 2), pmRvol=pm_r, orRvol=or_r, prevClose=pc,
                         advUsd=float(advusd.loc[d, s]), rule201PrevDay=bool(prevlow.loc[d, s] <= 0.9 * pprevc.loc[d, s])))
    rows.sort(key=lambda r: abs(r['gapPct']) * min(r['rvol'] or 1, 10), reverse=True)
    top = rows[:R['max_watch']]
    syms = sorted({r['symbol'] for r in top} | {'SPY'})
    m1 = m1_fetch(d, syms)
    bars = {}
    for s, b in m1.items():
        out = []
        for x in b:
            t = datetime.fromisoformat(x['t'].replace('Z', '+00:00')).astimezone(ET)
            out.append(dict(t=int(t.timestamp()), dt=t, o=x['o'], h=x['h'], l=x['l'], c=x['c'], v=x['v']))
        bars[s] = out
    early = d.isoformat() in EARLY
    nmin = 210 if early else 390
    for r in rows:
        r['coverage'] = round(len(bars.get(r['symbol'], [])) / nmin, 3) if r['symbol'] in bars else None
    spy = dict(prevClose=float(spy_c.iloc[i - 1]), sma20=float(spy_sma20.iloc[i - 1]), priorTrendUp=bool(spy_c.iloc[i - 1] > spy_sma20.iloc[i - 1]))
    tmp = f'{OUT}/{d}.pkl.tmp'
    pickle.dump(dict(date=d, early=early, spy=spy, candidates=rows, top=top, nGapCands=len(cands[d]), bars=bars), open(tmp, 'wb'))
    os.replace(tmp, f'{OUT}/{d}.pkl')
    return d, len(cands[d]), len(rows)
todo = [d for d in run_days if not os.path.exists(f'{OUT}/{d}.pkl')]
with ThreadPoolExecutor(2) as ex:
    for k, (d, a, b) in enumerate(ex.map(build, todo)):
        if k % 25 == 0: print('day', k, len(todo), d, 'gapcands', a, 'rvol_ok', b, flush=True)
print('done', flush=True)
