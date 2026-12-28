
import sys, os, gc, time
import numpy as np
import pandas as pd

t0 = time.time()
sys.path.insert(0, '/workspace/smallcap-universe')
from estimators import split_adjust

os.chdir('/workspace/smallcap-universe')
out_dir = '/workspace/strategy-scout-research/screens/event1227'
os.makedirs(out_dir, exist_ok=True)

# 1. Load spread_panel with minimal cols
sp = pd.read_parquet('spread_panel.parquet', columns=['ep','sym','date','close','cs20','adv20','sig20'])
for c in ['close','cs20','adv20','sig20']:
    sp[c] = sp[c].astype(np.float32)
common_eps = set(sp['ep'].unique())
print(f"Loaded spread_panel: {len(sp):,} rows ({time.time()-t0:.1f}s)", flush=True)

# 2. Load bars_episodes (only open/high/low/close/volume for common_eps)
be = pd.read_parquet('bars_episodes.parquet', columns=['ep','symbol','date','open','high','low','close','volume'])
be = be[be['ep'].isin(common_eps) & (be['volume']>0) & (be['high']>0) & (be['low']>0)].copy()
be = split_adjust(be)
be = be[['ep','date','a_open','a_close']].copy()
be['a_open'] = be['a_open'].astype(np.float32)
be['a_close'] = be['a_close'].astype(np.float32)
gc.collect()
print(f"Split-adjusted bars: {len(be):,} rows ({time.time()-t0:.1f}s)", flush=True)

df = sp.merge(be, on=['ep','date'], how='inner')
del sp, be
gc.collect()
df = df.sort_values(['ep','date']).reset_index(drop=True)
print(f"Merged & sorted: {len(df):,} rows ({time.time()-t0:.1f}s)", flush=True)

# 3. Prior-close inputs (known at t-1)
gb = df.groupby('ep', sort=False)
df['p_close'] = gb['close'].shift(1).astype(np.float32)
df['p_a_close'] = gb['a_close'].shift(1).astype(np.float32)
df['p_cs20'] = gb['cs20'].shift(1).astype(np.float32)
df['p_adv20'] = gb['adv20'].shift(1).astype(np.float32)
df['p_sig20'] = gb['sig20'].shift(1).astype(np.float32)
df['ret1'] = (df['a_close'] / df['p_a_close'] - 1.0).astype(np.float32)
df['bar_idx'] = gb.cumcount().astype(np.int32)
df.drop(columns=['cs20','adv20','sig20','p_a_close'], inplace=True)
gc.collect()

# 4. PIT S&P 500 exclusion
fja = pd.read_csv('/workspace/survfree-data/fja_intervals.csv')
fja['sym'] = fja['ticker'].astype(str).str.strip().str.replace('.', '-', regex=False)
fja['s'] = pd.to_datetime(fja['start_date'])
fja['e'] = pd.to_datetime(fja['end_date']).fillna(pd.Timestamp('2099-12-31'))
sp500_iv = {sym: list(zip(g['s'].to_numpy(), g['e'].to_numpy())) for sym, g in fja.groupby('sym')}

is_sp500 = np.zeros(len(df), dtype=bool)
dates_arr = df['date'].to_numpy()
for sym, ix in df.groupby('sym', sort=False).indices.items():
    ivs = sp500_iv.get(sym)
    if not ivs: continue
    d = dates_arr[ix]
    m = np.zeros(len(ix), dtype=bool)
    for s, e in ivs:
        m |= (d >= s) & (d <= e)
    is_sp500[ix] = m
df['is_sp500'] = is_sp500

# 5. Eligibility & per-side costs
valid = df['p_close'].notna() & df['p_cs20'].notna() & df['p_adv20'].notna() & df['p_sig20'].notna() & (df['p_adv20'] > 0)
df['elig5'] = (~df['is_sp500']) & valid & (df['p_close'] >= 5.0) & (df['p_adv20'] >= 5_000_000.0)
df['elig1'] = (~df['is_sp500']) & valid & (df['p_close'] >= 5.0) & (df['p_adv20'] >= 1_000_000.0)

h = df['p_cs20'] * np.float32(0.5)
for sz, col in [(200.0, 'c_200'), (10_000.0, 'c_10k'), (100_000.0, 'c_100k')]:
    imp = np.float32(0.10) * df['p_sig20'] * np.sqrt(np.float32(sz) / df['p_adv20'])
    df[col] = np.maximum(np.float32(0.0010), np.float32(1.5) * h + imp).astype(np.float32)

df.to_parquet(f'{out_dir}/panel_lean.parquet', index=False)
print(f"Saved panel_lean.parquet ({time.time()-t0:.1f}s)", flush=True)

# 6. Precompute daily EW control returns for elig5 and elig1 without keeping huge columns
gb = df.groupby('ep', sort=False)
last_ac = gb['a_close'].transform('last')
o1 = gb['a_open'].shift(-1)
clean = (df['ret1'].abs() <= 0.6)

ctrl5 = pd.DataFrame(index=np.sort(df['date'].unique()))
ctrl1 = pd.DataFrame(index=ctrl5.index)
m5 = df['elig5'] & clean
m1 = df['elig1'] & clean

ctrl5['n_elig'] = df.loc[m5].groupby('date').size()
ctrl1['n_elig'] = df.loc[m1].groupby('date').size()
ctrl5['ret1'] = df.loc[m5].groupby('date')['ret1'].mean()
ctrl1['ret1'] = df.loc[m1].groupby('date')['ret1'].mean()

for H in [1, 2, 3, 5, 10]:
    ac_h = gb['a_close'].shift(-H).fillna(last_ac)
    cc = (ac_h / df['a_close'] - 1.0)
    ctrl5[f'cc_{H}'] = cc[m5].groupby(df.loc[m5, 'date']).mean()
    ctrl1[f'cc_{H}'] = cc[m1].groupby(df.loc[m1, 'date']).mean()
    
    ac_oh = gb['a_close'].shift(-(H-1)).fillna(last_ac) if H > 1 else df['a_close']
    oc = (ac_oh / df['a_open'] - 1.0)
    ctrl5[f'oc_{H}'] = oc[m5].groupby(df.loc[m5, 'date']).mean()
    ctrl1[f'oc_{H}'] = oc[m1].groupby(df.loc[m1, 'date']).mean()

    o1c = (ac_h / o1 - 1.0)
    ctrl5[f'o1c_{H}'] = o1c[m5].groupby(df.loc[m5, 'date']).mean()
    ctrl1[f'o1c_{H}'] = o1c[m1].groupby(df.loc[m1, 'date']).mean()

ctrl5.to_parquet(f'{out_dir}/ctrl_elig5.parquet')
ctrl1.to_parquet(f'{out_dir}/ctrl_elig1.parquet')
print(f"elig5 mean n_elig: dev={ctrl5.loc['2016':'2020','n_elig'].mean():.1f}, test={ctrl5.loc['2021':,'n_elig'].mean():.1f}")
print(f"elig1 mean n_elig: dev={ctrl1.loc['2016':'2020','n_elig'].mean():.1f}, test={ctrl1.loc['2021':,'n_elig'].mean():.1f}")
print(f"All done in {time.time()-t0:.1f}s", flush=True)
