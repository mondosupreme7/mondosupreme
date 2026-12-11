"""Live reproduction: do the Dec 1-10, 2026 live day-trade ledger trades reproduce in the study-1 engine port (sim.py)?
Same engine, same rules v1.1, same 0.05%/side slippage; only the BARS differ:
  IEX    = Alpaca IEX 1-minute bars (what study 1 used; sparse minutes, IEX volume)
  SIP    = Alpaca SIP 1-minute bars (consolidated)
  HYBRID = what the live engine reads: Yahoo 1-minute OHLC+volume, with Alpaca IEX OHLC overlaid on minutes that have an IEX bar
The watchlist is the live book's own post-open plan table for the day (symbols, gap, prior close, OR RVOL), so this isolates the data
feed and the engine from universe selection. Sizing uses the live start-of-day equity. Data only, no orders, keys never printed."""
import sys, os, json, re, pickle, subprocess, time
sys.path.insert(0, os.path.dirname(__file__)); sys.path.insert(0, '/workspace/dt-backtest/engine_ref')
import alp, sim, dtlib as D
import pandas as pd
from datetime import datetime, date, time as dtime, timedelta
from zoneinfo import ZoneInfo
ET = ZoneInfo('America/New_York'); UTC = ZoneInfo('UTC')
REPO = sys.argv[1] if len(sys.argv) > 1 else '/workspace/measurement-pr'
OUT = sys.argv[2] if len(sys.argv) > 2 else '/workspace/dt-backtest/results'
DAYS = ['2026-12-01', '2026-12-03', '2026-12-04', '2026-12-07', '2026-12-08', '2026-12-09', '2026-12-10']  # 12-02 has no plan file and no live trade

led = json.load(open(f'{REPO}/stocks/day-trade/engine/ledger.json'))
live = led['closedTrades']
start_eq = {}
eq = 1000.0
for d in sorted({t['date'] for t in live} | set(DAYS)):
    start_eq[d] = eq
    eq += sum(t['pnl'] for t in live if t['date'] == d)
for r in led['dailyLog']:
    if r.get('equityStart'): start_eq[r['date']] = r['equityStart']

WL = json.load(open(f'{OUT}/watchlists_by_run.json'))  # post-OR watchlist.json versions from git history (the live book's own list)
def runs(d): return [w for w in WL if w['date'] == d]
def plan_names(d):
    seen = {}
    for w in runs(d):
        for n in w['names']: seen[n['symbol']] = dict(symbol=n['symbol'], gapPct=n['gapPct'], orRvol=n['orRvol'], prevClose=n['prevClose'], r201=n['rule201PrevDay'], liveOrHigh=n['orHigh'], liveOrLow=n['orLow'])
    return list(seen.values())
def eligible(d, sym, entry_hhmm):
    """A live entry at this minute could only use the latest post-OR list generated at or before it (first list if none yet)."""
    rs = runs(d); cur = rs[0]
    for w in rs:
        if w['genAt'][11:16] <= entry_hhmm: cur = w
    return sym in {n['symbol'] for n in cur['names']}

df = pd.concat([pd.read_pickle('/workspace/dt-backtest/data/daily_sip.pkl'), pd.read_pickle('/workspace/dt-backtest/data/daily_sip_ext.pkl')]).drop_duplicates(['sym', 'date'])
df['date'] = pd.to_datetime(df['date']).dt.date
def daily(sym): return df[df.sym == sym].sort_values('date').reset_index(drop=True)
spy = daily('SPY')

def utc(d, h, m): return datetime.combine(date.fromisoformat(d), dtime(h, m), ET).astimezone(UTC).strftime('%Y-%m-%dT%H:%M:%SZ')
def conv(b):
    t = datetime.fromisoformat(b['t'].replace('Z', '+00:00')).astimezone(ET)
    return dict(t=int(t.timestamp()), dt=t, o=b['o'], h=b['h'], l=b['l'], c=b['c'], v=b['v'])
def alp_bars(syms, d, feed):
    o = alp.bars_multi(sorted(syms), '1Min', utc(d, 9, 30), utc(d, 16, 0), feed=feed, cache_key=f'lr_{feed}_{d}_' + '_'.join(sorted(syms))[:80])
    return {s: [conv(x) for x in b] for s, b in o.items()}

YC = {}
def yahoo(sym):
    if sym in YC: return YC[sym]
    bars = []
    for a, b in (('2026-12-01', '2026-12-06'), ('2026-12-07', '2026-12-12')):
        p1 = int(datetime.combine(date.fromisoformat(a), dtime(0, 0), ET).timestamp()); p2 = int(datetime.combine(date.fromisoformat(b), dtime(0, 0), ET).timestamp())
        url = f'https://query1.finance.yahoo.com/v8/finance/chart/{sym}?interval=1m&period1={p1}&period2={p2}&includePrePost=false'
        j = D.curl_json(url); res = (j.get('chart') or {}).get('result')
        if not res: continue
        r = res[0]; q = r['indicators']['quote'][0]
        for i, ts in enumerate(r.get('timestamp') or []):
            o, h, l, c, v = (q[k][i] for k in ('open', 'high', 'low', 'close', 'volume'))
            if None in (o, h, l, c): continue
            bars.append(dict(t=ts, dt=datetime.fromtimestamp(ts, ET), o=o, h=h, l=l, c=c, v=v or 0))
    YC[sym] = bars; return bars

def hybrid(sym, d, iexbars):
    day = date.fromisoformat(d)
    yb = [b for b in yahoo(sym) if b['dt'].date() == day and dtime(9, 30) <= b['dt'].time() < dtime(16, 0)]
    found = {int(b['t']) // 60: b for b in iexbars if b['c'] and b['c'] > 0}
    out = []
    for b in yb:
        x = dict(b); alt = found.get(int(b['t']) // 60)
        if alt: x.update(o=alt['o'], h=alt['h'], l=alt['l'], c=alt['c'])
        out.append(x)
    return out

def day_dict(d, names, bars):
    i = int((spy.date < date.fromisoformat(d)).sum())  # index of first date >= d
    prior = spy.iloc[:i]
    spyd = dict(prevClose=float(prior.c.iloc[-1]), sma20=float(prior.c.tail(20).mean()), priorTrendUp=bool(runs(d)[-1]['spy']['priorTrendUp']))
    cands = []
    for n in names:
        s = daily(n['symbol']); s = s[s.date < date.fromisoformat(d)]
        r201 = bool(n['r201'])
        cands.append(dict(n, rvol=n['orRvol'], pmRvol=None, coverage=1.0, advUsd=1e9, rule201PrevDay=r201))
    return dict(date=date.fromisoformat(d), early=False, spy=spyd, candidates=cands, nGapCands=len(cands), bars=bars)

res = {'iex': [], 'sip': [], 'hybrid': []}; cover = {}; blk = {}; orlevels = {}
for d in DAYS:
    allnames = plan_names(d); syms = [n['symbol'] for n in allnames] + ['SPY']
    iex = alp_bars(syms, d, 'iex'); sip = alp_bars(syms, d, 'sip')
    src = {'iex': iex, 'sip': sip, 'hybrid': {s: hybrid(s, d, iex.get(s, [])) for s in syms}}
    rs = runs(d)
    for k, bars in src.items():
        cover[(d, k)] = {s: len(b) for s, b in bars.items()}
        for i, w in enumerate(rs):
            lo = '00:00' if i == 0 else w['genAt'][11:16]; hi = '24:00' if i == len(rs) - 1 else rs[i + 1]['genAt'][11:16]
            names = [dict(symbol=n['symbol'], gapPct=n['gapPct'], orRvol=n['orRvol'], prevClose=n['prevClose'], r201=n['rule201PrevDay'], liveOrHigh=n['orHigh'], liveOrLow=n['orLow']) for n in w['names']]
            trades, blocked = sim.run_day(day_dict(d, names, {s: b for s, b in bars.items() if s in {n['symbol'] for n in names} | {'SPY'}}), sim.VARIANTS['V0_baseline_v1.1'], 0.0005, base_equity=start_eq[d], min_cov=0.0)
            blk[f'{d}|{k}|{w["genAt"][11:16]}'] = blocked
            for n in names:
                ob = [x for x in bars.get(n['symbol'], []) if x['dt'].time() < dtime(9, 35)]
                if ob: orlevels.setdefault(f'{d}|{k}', {})[n['symbol']] = (round(max(x['h'] for x in ob), 3), round(min(x['l'] for x in ob), 3), n['liveOrHigh'], n['liveOrLow'])
            for t in trades:
                hm = t['entryDt'].strftime('%H:%M')
                if not (lo <= hm < hi): continue
                res[k].append(dict(date=d, symbol=t['symbol'], side=t['side'], setup=t['setup'], entryEt=hm, entry=round(t['entry'], 4),
                                   exitEt=t['exitDt'].strftime('%H:%M'), exit=round(t['exit'], 4), exitReason=t['exitReason'], r=round(t['r'], 3), qty=t['qty']))
json.dump(dict(res=res, liveTrades=[{k: t[k] for k in ('date', 'symbol', 'side', 'setup', 'openedEt', 'entry', 'exitEt', 'exit', 'exitReason', 'r', 'qty')} for t in live],
               blocked=blk, orLevels=orlevels, minuteCounts={f'{d}|{k}': v for (d, k), v in cover.items()}, startEquity=start_eq), open(f'{OUT}/live_repro.json', 'w'), indent=1)
print('done', {k: len(v) for k, v in res.items()})
