"""SIP variant of prep_days.py: identical logic, but consolidated SIP 1-minute and 5-minute bars (feed=sip) and data/days_sip output.
Step 2: point-in-time watchlists per session from Alpaca data (no orders, keys never printed).
- Universe/ADV/gap/Rule 201/SPY 20-day: SIP daily bars (consolidated), same quantities the live engine reads from Yahoo.
- RVOL: IEX volume vs IEX volume (premarket 4:00-9:30 and first 5-min bar vs the prior 9 sessions), max of the two, as premarket_plan.py.
- Intraday: IEX 1-minute regular-session bars for every gap+RVOL candidate and SPY.
Writes data/days/YYYY-MM-DD.pkl. Rules are read from the engine's dtlib.R (v1.1), unchanged."""
import sys, os, json, pickle, re, math
sys.path.insert(0, os.path.dirname(__file__)); sys.path.insert(0, '/workspace/dt-backtest/engine_ref')
import alp, dtlib as D
import pandas as pd
from datetime import datetime, date, time as dtime, timedelta
from zoneinfo import ZoneInfo
from concurrent.futures import ThreadPoolExecutor
ET = ZoneInfo('America/New_York'); UTC = ZoneInfo('UTC')
R = D.R
OUT = '/workspace/dt-backtest/data/days_sip'; os.makedirs(OUT, exist_ok=True)
START = date.fromisoformat(os.environ.get('DT_START', '2024-06-03')); END = date.fromisoformat(os.environ.get('DT_END', '2026-11-30'))

df = pd.read_pickle('/workspace/dt-backtest/data/daily_sip.pkl')
if os.path.exists('/workspace/dt-backtest/data/daily_sip_ext.pkl'):
    df = pd.concat([df, pd.read_pickle('/workspace/dt-backtest/data/daily_sip_ext.pkl')]).drop_duplicates(['sym', 'date'])
df['date'] = pd.to_datetime(df['date']).dt.date
assets = {x['symbol']: x for x in json.load(open('/workspace/dt-backtest/data/assets.json'))}
BADNAME = re.compile(r'\b(warrants?|units?|rights?)\b', re.I)
sessions = sorted(df[df.sym == 'SPY'].date.unique())
sidx = {d: i for i, d in enumerate(sessions)}
run_days = [d for d in sessions if START <= d <= END]
print('sessions', len(run_days), run_days[0], run_days[-1], flush=True)

# wide tables
close = df.pivot(index='date', columns='sym', values='c').reindex(sessions)
opn = df.pivot(index='date', columns='sym', values='o').reindex(sessions)
low = df.pivot(index='date', columns='sym', values='l').reindex(sessions)
vol = df.pivot(index='date', columns='sym', values='v').reindex(sessions)
adv_sh = vol.shift(1).rolling(63, min_periods=40).mean()        # 3-month average volume known before the open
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
    ss = [s for s in g[m].index if names_ok.get(s)]
    cands[d] = ss
n_c = sum(len(v) for v in cands.values()); print('gap+price+ADV candidates', n_c, 'avg/day', round(n_c / len(run_days), 1), flush=True)
liq = [(advusd.loc[d] >= R['min_adv_usd']) & (prevc.loc[d] >= R['min_price']) for d in run_days[::20]]
print('liquid universe size (sampled days):', [int(x.sum()) for x in liq], flush=True)

def utc(d, h, m):
    return datetime.combine(d, dtime(h, m), ET).astimezone(UTC).strftime('%Y-%m-%dT%H:%M:%SZ')

# premarket / first-5m IEX volume needed: for each candidate day d, the symbol on d and its prior 9 sessions
need = {}
for d, ss in cands.items():
    i = sidx[d]
    for k in range(0, 10):
        if i - k < 0: continue
        need.setdefault(sessions[i - k], set()).update(ss)
def pm_fetch(D_):
    ss = sorted(need[D_]); res = {}
    for j in range(0, len(ss), 150):
        b = ss[j:j + 150]
        o = alp.bars_multi(b, '5Min', utc(D_, 4, 0), utc(D_, 9, 34), feed='sip', cache_key=f'sip_pm5_{D_}_{j}' + ('' if os.environ.get('DT_START') is None else '_' + __import__('hashlib').md5(','.join(b).encode()).hexdigest()[:10]))
        for s, bars in o.items():
            pm = 0; orv = 0
            for x in bars:
                t = datetime.fromisoformat(x['t'].replace('Z', '+00:00')).astimezone(ET)
                if t.time() < dtime(9, 30): pm += x['v']
                elif t.time() == dtime(9, 30): orv += x['v']
            res[s] = (pm, orv)
    return D_, res
pmv = {}
with ThreadPoolExecutor(3) as ex:
    for k, (D_, res) in enumerate(ex.map(pm_fetch, sorted(need))):
        pmv[D_] = res
        if k % 50 == 0: print('pm5', k, len(need), flush=True)

def m1_fetch(d, ss):
    o = {}
    for j in range(0, len(ss), 40):
        o.update(alp.bars_multi(ss[j:j + 40], '1Min', utc(d, 9, 30), utc(d, 16, 0), feed='sip', cache_key=f'sip_m1_{d}_{j}_{len(ss)}' + ('' if os.environ.get('DT_START') is None else '_' + __import__('hashlib').md5(','.join(ss[j:j + 40]).encode()).hexdigest()[:10])))
    return o

def build(d):
    if os.path.exists(f'{OUT}/{d}.pkl'): return d, 0, 0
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
                         advUsd=float(advusd.loc[d, s]), rule201PrevDay=bool(prevlow.loc[d, s] <= 0.9 * pprevc.loc[d, s]),
                         sipVolPrev=float(vol.shift(1).loc[d, s])))
    syms = sorted({r['symbol'] for r in rows} | {'SPY'})
    m1 = m1_fetch(d, syms)
    bars = {}
    for s, b in m1.items():
        out = []
        for x in b:
            t = datetime.fromisoformat(x['t'].replace('Z', '+00:00')).astimezone(ET)
            out.append(dict(t=int(t.timestamp()), dt=t, o=x['o'], h=x['h'], l=x['l'], c=x['c'], v=x['v']))
        bars[s] = out
    st = D.session_times(d) if d.isoformat() in D.EARLY_CLOSES else None
    early = d.isoformat() in EARLY
    nmin = 210 if early else 390
    for r in rows:
        r['coverage'] = round(len(bars.get(r['symbol'], [])) / nmin, 3)
        r['iexVolToday'] = sum(x['v'] for x in bars.get(r['symbol'], []))
    spy = dict(prevClose=float(spy_c.iloc[i - 1]), sma20=float(spy_sma20.iloc[i - 1]), priorTrendUp=bool(spy_c.iloc[i - 1] > spy_sma20.iloc[i - 1]))
    pickle.dump(dict(date=d, early=early, spy=spy, candidates=rows, nGapCands=len(cands[d]), bars=bars), open(f'{OUT}/{d}.pkl', 'wb'))
    return d, len(cands[d]), len(rows)

EARLY = {'2024-07-03', '2024-11-29', '2024-12-24', '2025-07-03', '2025-11-28', '2025-12-24', '2026-11-27'}
todo = [d for d in run_days if not os.path.exists(f'{OUT}/{d}.pkl')][::-1]
with ThreadPoolExecutor(5) as ex:
    for k, (d, a, b) in enumerate(ex.map(build, todo)):
        if k % 25 == 0: print('day', k, len(todo), d, 'gapcands', a, 'rvol_ok', b, flush=True)
print('done', flush=True)
