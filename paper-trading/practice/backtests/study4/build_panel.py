"""Build daily SIP panel 2023-01..2026-12 (warm-up + study windows)."""
import pandas as pd, numpy as np, json, re, sys
sys.path.insert(0,'/workspace/dt-backtest/engine_ref'); import dtlib as D
a = pd.read_pickle('/workspace/dt-backtest/data/daily_sip.pkl')
a = pd.concat([a, pd.read_pickle('/workspace/dt-backtest/data/daily_sip_ext.pkl')]).drop_duplicates(['sym','date'])
w = pd.read_pickle('daily_sip_2023.pkl')
df = pd.concat([w, a]).drop_duplicates(['sym','date']).sort_values(['sym','date'])
df['date'] = pd.to_datetime(df['date']).dt.date
# seam check: drop symbols whose 2023-12-29 -> 2024-01-02 close ratio looks like an unadjusted split mismatch
s1 = df[df.date <= pd.Timestamp('2023-12-31').date()].groupby('sym').c.last()
s2 = df[df.date >= pd.Timestamp('2024-01-02').date()].groupby('sym').c.first()
rat = (s2 / s1).dropna()
bad = set(rat[(rat > 1.6) | (rat < 0.6)].index)
print('seam-suspect symbols (excluded from warm-up use):', len(bad), sorted(bad)[:30])
df = df[~((df.sym.isin(bad)) & (df.date < pd.Timestamp('2024-01-02').date()))]
assets = {x['symbol']: x for x in json.load(open('/workspace/dt-backtest/data/assets.json'))}
BAD = re.compile(r'\b(warrants?|units?|rights?)\b', re.I)
ok = {s: (not D.is_leveraged(s, assets.get(s, {}).get('name') or '') and not BAD.search(assets.get(s, {}).get('name') or '')) for s in df.sym.unique()}
spy = df[df.sym == 'SPY'].date
sessions = sorted(spy.unique())
P = {k: df.pivot(index='date', columns='sym', values=k).reindex(sessions) for k in 'ohlcv'}
pd.to_pickle(dict(P=P, ok=ok, sessions=sessions), 'panel4.pkl')
print(len(sessions), sessions[0], sessions[-1], P['c'].shape)
