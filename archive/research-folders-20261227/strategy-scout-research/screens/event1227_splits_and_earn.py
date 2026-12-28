
import os, json, pickle, re, time
import numpy as np
import pandas as pd

t0 = time.time()
OUT = '/workspace/strategy-scout-research/screens/event1227'
df = pd.read_parquet(f'{OUT}/panel_lean.parquet')
ctrl5 = pd.read_parquet(f'{OUT}/ctrl_elig5.parquet')
ctrl1 = pd.read_parquet(f'{OUT}/ctrl_elig1.parquet')
print(f"Loaded panel_lean ({len(df):,}) in {time.time()-t0:.1f}s", flush=True)

# Helper to compute forward returns and exit costs for a subset of row indices in df
# df is sorted by (ep, date)
ep_arr = df['ep'].to_numpy()
ac_arr = df['a_close'].to_numpy(dtype=np.float64)
ao_arr = df['a_open'].to_numpy(dtype=np.float64)
c200_arr = df['c_200'].to_numpy(dtype=np.float64)
c10k_arr = df['c_10k'].to_numpy(dtype=np.float64)
c100k_arr = df['c_100k'].to_numpy(dtype=np.float64)

# Find last index of each episode
ep_end = np.empty(len(df), dtype=np.int64)
# Since df is grouped contiguously by ep:
change = np.flatnonzero(ep_arr[1:] != ep_arr[:-1])
ends = np.append(change, len(df) - 1)
starts = np.insert(change + 1, 0, 0)
for s, e in zip(starts, ends):
    ep_end[s:e+1] = e

def get_fwd(idx, mode, H):
    """mode: 'cc' (close t -> close t+H), 'oc' (open t -> close t+H-1), 'o1c' (open t+1 -> close t+H)"""
    idx = np.asarray(idx, dtype=np.int64)
    e_end = ep_end[idx]
    if mode == 'cc':
        exit_i = np.minimum(idx + H, e_end)
        ret = ac_arr[exit_i] / ac_arr[idx] - 1.0
        c10k = c10k_arr[idx] + c10k_arr[exit_i]
        c200 = c200_arr[idx] + c200_arr[exit_i]
        c100k = c100k_arr[idx] + c100k_arr[exit_i]
    elif mode == 'oc':
        exit_i = np.minimum(idx + (H - 1), e_end)
        ret = ac_arr[exit_i] / ao_arr[idx] - 1.0
        c10k = c10k_arr[idx] + c10k_arr[exit_i]
        c200 = c200_arr[idx] + c200_arr[exit_i]
        c100k = c100k_arr[idx] + c100k_arr[exit_i]
    elif mode == 'o1c':
        ent_i = idx + 1
        valid = ent_i <= e_end
        exit_i = np.minimum(idx + H, e_end)
        ret = np.where(valid, ac_arr[exit_i] / ao_arr[np.minimum(ent_i, e_end)] - 1.0, np.nan)
        c10k = np.where(valid, c10k_arr[np.minimum(ent_i, e_end)] + c10k_arr[exit_i], np.nan)
        c200 = np.where(valid, c200_arr[np.minimum(ent_i, e_end)] + c200_arr[exit_i], np.nan)
        c100k = np.where(valid, c100k_arr[np.minimum(ent_i, e_end)] + c100k_arr[exit_i], np.nan)
    return ret, c200, c10k, c100k

def summarize(dates, ex, rt200, rt10k, rt100k, label, sign=1.0):
    m = np.isfinite(ex) & np.isfinite(rt10k)
    dates = pd.Series(dates).iloc[m].reset_index(drop=True)
    ex = np.asarray(ex)[m] * sign
    rt200 = np.asarray(rt200)[m]
    rt10k = np.asarray(rt10k)[m]
    rt100k = np.asarray(rt100k)[m]
    n = len(ex)
    if n < 5:
        return f"{label}: n={n} (too few)"
    mean = float(np.mean(ex))
    k_trim = max(1, int(np.floor(0.01 * n)))
    ex_sorted = np.sort(ex)
    tmean = float(np.mean(ex_sorted[:-k_trim])) if n > k_trim else mean
    med = float(np.median(ex))
    # Date-clustered t-stat
    daily = pd.Series(ex).groupby(dates).mean()
    n_days = len(daily)
    t_day = float(daily.mean() / (daily.std(ddof=1) / np.sqrt(n_days))) if n_days > 1 and daily.std(ddof=1) > 0 else np.nan
    t_trd = float(mean / (np.std(ex, ddof=1) / np.sqrt(n))) if n > 1 and np.std(ex, ddof=1) > 0 else np.nan
    mde_ir = 2.80 / np.sqrt(n_days) if n_days > 0 else np.nan
    cs10 = float(np.mean(rt10k) / 2.0)
    cs200 = float(np.mean(rt200) / 2.0)
    cs100 = float(np.mean(rt100k) / 2.0)
    net10 = mean - float(np.mean(rt10k))
    net10_a = mean - 1.5 * float(np.mean(rt10k))
    net10_b = mean - 2.0 * float(np.mean(rt10k))
    # Diagnostic 2016-2019 vs 2020
    yrs = dates.dt.year
    m1619 = yrs.between(2016, 2019)
    m20 = (yrs == 2020)
    diag = ""
    if m1619.any() or m20.any():
        v1619 = f"{np.mean(ex[m1619])*100:+.2f}%(n={m1619.sum()})" if m1619.any() else "n=0"
        v20 = f"{np.mean(ex[m20])*100:+.2f}%(n={m20.sum()})" if m20.any() else "n=0"
        diag = f" | 16-19[FLAG]:{v1619} 2020:{v20}"
    return (f"{label}: n={n} d={n_days} MDE_IR={mde_ir:.3f} | "
            f"mean={mean*100:+.3f}% trim1%={tmean*100:+.3f}% med={med*100:+.3f}% t_d={t_day:+.2f} t_tr={t_trd:+.2f} | "
            f"cost/side(200/10k/100k)={cs200*100:.3f}/{cs10*100:.3f}/{cs100*100:.3f}% | "
            f"net10k(base/1.5x/2x)={net10*100:+.3f}/{net10_a*100:+.3f}/{net10_b*100:+.3f}%{diag}")

# ==============================================================================
# IDEA 4: FORWARD SPLITS (RETEST ON FROZEN SMALL-CAP UNIVERSE)
# ==============================================================================
print("\n" + "="*80)
print("IDEA 4: FORWARD SPLITS OUTSIDE S&P 500")
print("="*80)
ca = json.load(open('/workspace/smallcap-universe/corp_actions.json'))
fs = pd.DataFrame(ca['forward_splits'])
fs['sym'] = fs['symbol'].astype(str).str.replace('.', '-', regex=False)
fs['ex_date'] = pd.to_datetime(fs['ex_date'])
fs = fs[(fs['ex_date'] >= '2016-01-01') & (fs['ex_date'] <= '2026-12-10')].drop_duplicates(['sym', 'ex_date'])

# Match to df on (sym, date == ex_date) or next trading day if ex_date is non-trading
df_idx = df[['sym','date','elig5','elig1','ret1']].copy()
df_idx['row_i'] = np.arange(len(df), dtype=np.int64)
m_fs = fs.merge(df_idx, left_on=['sym','ex_date'], right_on=['sym','date'], how='inner')
# Deduplicate if multiple episodes share sym+date (keep first)
m_fs = m_fs.drop_duplicates(['sym','ex_date'])

for tag, ecol, ctrl in [('PRIMARY $5M', 'elig5', ctrl5), ('SENSITIVITY $1M', 'elig1', ctrl1)]:
    sub = m_fs[m_fs[ecol] & (m_fs['ret1'].abs() <= 0.6)].copy()
    sub['year'] = sub['ex_date'].dt.year
    dev = sub[sub['year'].between(2016, 2020)]
    tst = sub[sub['year'] >= 2021]
    print(f"\n--- Forward Splits [{tag}]: total 2016+ n={len(sub)}, dev(16-20) n={len(dev)}, test(21+) n={len(tst)} ---")
    print("  by year:", sub['year'].value_counts().sort_index().to_dict())
    for mode, H in [('oc', 1), ('oc', 5), ('oc', 10), ('cc', 1), ('cc', 3), ('cc', 5), ('cc', 10)]:
        col = f'{mode}_{H}'
        for split_name, part in [('DEV ', dev), ('TEST', tst)]:
            ret, r200, r10k, r100k = get_fwd(part['row_i'].to_numpy(), mode, H)
            ex = ret - part['ex_date'].map(ctrl[col]).to_numpy()
            print(" ", summarize(part['ex_date'], ex, r200, r10k, r100k, f"{split_name} {col}"))

# ==============================================================================
# IDEA 3: EDGAR 8-K ITEM 2.02 EARNINGS DRIFT & REACTION (RETEST)
# ==============================================================================
print("\n" + "="*80)
print("IDEA 3: EDGAR 8-K ITEM 2.02 POST-EARNINGS DRIFT & REACTION")
print("="*80)
ev = pickle.load(open('/workspace/strategy-scout-research/screens/refocus/earn_8k_202.pkl', 'rb'))
ev = ev[ev['form'] == '8-K'].copy()
ev['acc'] = pd.to_datetime(ev['acceptance'], utc=True).dt.tz_convert('America/New_York')
ev['adate'] = ev['acc'].dt.tz_localize(None).dt.normalize()
ev['mins'] = ev['acc'].dt.hour * 60 + ev['acc'].dt.minute
ev['before_open'] = ev['mins'] < 9 * 60 + 30
ev['after_close'] = ev['mins'] >= 16 * 60
ev['during_mkt'] = (~ev['before_open']) & (~ev['after_close'])

# Map CIK -> symbols using (a) ev.tickers + (b) normalized company name matching against episodes_classified
ec = pd.read_parquet('/workspace/smallcap-universe/episodes_classified.parquet')
ec_com = ec[ec['label'] == 'common'].copy()

def norm_name(s):
    if not isinstance(s, str): return ''
    s = s.upper()
    s = re.sub(r'[^A-Z0-9 ]', ' ', s)
    s = re.sub(r'\b(INC|INCORPORATED|CORP|CORPORATION|CO|COMPANY|LTD|LIMITED|LLC|LP|PLC|HOLDINGS|HOLDING|GROUP|COM|COMMON|STOCK|SHS|NEW|DE|DEL|CLASS|CL|A|B)\b', ' ', s)
    s = re.sub(r'\s+', ' ', s).strip()
    return s

ec_com['nname'] = ec_com['dirname'].fillna(ec_com['descr']).map(norm_name)
name_to_syms = {}
for nn, g in ec_com[ec_com['nname'].str.len() >= 4].groupby('nname'):
    syms = list(g['sym'].unique())
    if len(syms) <= 2:
        name_to_syms[nn] = syms

# Load cached CIK names from cik_tick.pkl
ct_cache = pickle.load(open('/workspace/strategy-scout-research/screens/area3c2/cik_tick.pkl', 'rb'))
subs_name = ct_cache.get('subs_name', {})
subs_tick = ct_cache.get('subs_tick', {})

# Check coverage before and after name mapping
all_elig5_syms = set(df.loc[df['elig5'], 'sym'].unique())
dev_elig5_syms = set(df.loc[df['elig5'] & (df['date'].dt.year <= 2020), 'sym'].unique())
test_elig5_syms = set(df.loc[df['elig5'] & (df['date'].dt.year >= 2021), 'sym'].unique())

ev_ticks = set()
for t in ev['tickers'].dropna():
    for x in t.split(','):
        if x: ev_ticks.add(x.replace('.', '-'))

# Build CIK -> ticker list combining ev.tickers, subs_tick, and name_to_syms
cik_to_syms = {}
for cik, tstr in zip(ev['cik'], ev['tickers']):
    c = int(cik)
    s = cik_to_syms.setdefault(c, set())
    if isinstance(tstr, str):
        for x in tstr.split(','):
            if x: s.add(x.replace('.', '-'))
    for x in subs_tick.get(c, []):
        if x: s.add(x.replace('.', '-'))
    nm = norm_name(subs_name.get(c, ''))
    if nm in name_to_syms:
        for x in name_to_syms[nm]:
            s.add(x)

mapped_syms_all = set().union(*cik_to_syms.values()) if cik_to_syms else set()
print(f"Coverage vs elig5 symbols (ticker-only): all={len(all_elig5_syms & ev_ticks)}/{len(all_elig5_syms)} ({len(all_elig5_syms & ev_ticks)/len(all_elig5_syms)*100:.1f}%), dev={len(dev_elig5_syms & ev_ticks)}/{len(dev_elig5_syms)} ({len(dev_elig5_syms & ev_ticks)/len(dev_elig5_syms)*100:.1f}%), test={len(test_elig5_syms & ev_ticks)}/{len(test_elig5_syms)} ({len(test_elig5_syms & ev_ticks)/len(test_elig5_syms)*100:.1f}%)")
print(f"Coverage vs elig5 symbols (+name map):   all={len(all_elig5_syms & mapped_syms_all)}/{len(all_elig5_syms)} ({len(all_elig5_syms & mapped_syms_all)/len(all_elig5_syms)*100:.1f}%), dev={len(dev_elig5_syms & mapped_syms_all)}/{len(dev_elig5_syms)} ({len(dev_elig5_syms & mapped_syms_all)/len(dev_elig5_syms)*100:.1f}%), test={len(test_elig5_syms & mapped_syms_all)}/{len(test_elig5_syms)} ({len(test_elig5_syms & mapped_syms_all)/len(test_elig5_syms)*100:.1f}%)")

# Compute reaction day (rday):
# before_open -> same trading day (or next if weekend/holiday)
# after_close -> next trading day
# during_mkt -> same trading day (for close entry); note open entry on rday only valid for before_open or after_close!
cal = np.sort(df['date'].unique())
ad_np = ev['adate'].to_numpy(dtype='datetime64[ns]')
pos_left = np.searchsorted(cal, ad_np, side='left')
pos_right = np.searchsorted(cal, ad_np, side='right')
pos = np.where(ev['after_close'].to_numpy(), pos_right, pos_left)
ev['rday'] = [pd.Timestamp(cal[i]) if i < len(cal) else pd.NaT for i in pos]
ev = ev[(ev['rday'] >= '2016-01-01') & (ev['rday'] <= '2026-12-10')].copy()
ev['sym_list'] = ev['cik'].map(lambda c: list(cik_to_syms.get(int(c), [])))
ev = ev.explode('sym_list').rename(columns={'sym_list': 'sym'})
ev = ev.dropna(subset=['sym', 'rday']).drop_duplicates(['sym', 'rday'])

# Join to df
df_e = df[['sym','date','elig5','elig1','ret1','a_open','a_close','p_close']].copy()
# compute exact opening gap on rday using prior split-adjusted close
p_ac = df.groupby('ep', sort=False)['a_close'].shift(1).to_numpy()
df_e['gap'] = (df['a_open'].to_numpy() / p_ac - 1.0).astype(np.float32)
df_e['row_i'] = np.arange(len(df), dtype=np.int64)

j = ev[['sym','rday','before_open','after_close','during_mkt']].merge(
    df_e, left_on=['sym','rday'], right_on=['sym','date'], how='inner'
).drop_duplicates(['sym','rday'])
j['year'] = j['rday'].dt.year

for tag, ecol, ctrl in [('PRIMARY $5M', 'elig5', ctrl5), ('SENSITIVITY $1M', 'elig1', ctrl1)]:
    sub = j[j[ecol] & (j['ret1'].abs() <= 0.6)].copy()
    sub['ear'] = sub['ret1'] - sub['rday'].map(ctrl['ret1'])
    # Compute yearly rolling/expanding or within-dev/test quantiles? Use strictly expanding or fixed thresholds (and within-year pct for comparability with refocus)
    # Better: fixed reaction thresholds (e.g. EAR >= +5%, >= +10%, <= -5%, <= -10%; Gap >= +5%, <= -5%) AND top/bottom 20%/10% by dev cutoffs!
    dev = sub[sub['year'].between(2016, 2020)].copy()
    tst = sub[sub['year'] >= 2021].copy()
    q80_ear, q90_ear, q20_ear, q10_ear = dev['ear'].quantile([0.8, 0.9, 0.2, 0.1])
    # For open entry (strictly known before rday open: before_open or after_close filings only)
    dev_o = dev[~dev['during_mkt']]
    q80_gap, q90_gap, q20_gap, q10_gap = dev_o['gap'].quantile([0.8, 0.9, 0.2, 0.1])
    print(f"\n--- 8-K 2.02 [{tag}]: total n={len(sub)}, dev n={len(dev)}, test n={len(tst)} ---")
    print(f"  Dev EAR cutoffs: q10={q10_ear*100:+.2f}%, q20={q20_ear*100:+.2f}%, q80={q80_ear*100:+.2f}%, q90={q90_ear*100:+.2f}%")
    print(f"  Dev Gap cutoffs: q10={q10_gap*100:+.2f}%, q20={q20_gap*100:+.2f}%, q80={q80_gap*100:+.2f}%, q90={q90_gap*100:+.2f}%")
    
    tests = [
        ("Top20% EAR, close->+1d", lambda d: d['ear'] >= q80_ear, 'cc', 1, 1.0),
        ("Top20% EAR, close->+5d", lambda d: d['ear'] >= q80_ear, 'cc', 5, 1.0),
        ("Top20% EAR, close->+10d", lambda d: d['ear'] >= q80_ear, 'cc', 10, 1.0),
        ("Top10% EAR, close->+5d", lambda d: d['ear'] >= q90_ear, 'cc', 5, 1.0),
        ("Top10% EAR, close->+10d", lambda d: d['ear'] >= q90_ear, 'cc', 10, 1.0),
        ("Top20% EAR, nextOpen->+5d", lambda d: d['ear'] >= q80_ear, 'o1c', 5, 1.0),
        ("Top20% EAR, nextOpen->+10d", lambda d: d['ear'] >= q80_ear, 'o1c', 10, 1.0),
        ("Bot20% EAR (long), close->+5d", lambda d: d['ear'] <= q20_ear, 'cc', 5, 1.0),
        ("Bot20% EAR (long), close->+10d", lambda d: d['ear'] <= q20_ear, 'cc', 10, 1.0),
        ("Bot10% EAR (short), close->+5d", lambda d: d['ear'] <= q10_ear, 'cc', 5, -1.0),
        ("Bot10% EAR (short), close->+10d", lambda d: d['ear'] <= q10_ear, 'cc', 10, -1.0),
        ("Top20% Gap (pre/post), open->+1d", lambda d: (~d['during_mkt']) & (d['gap'] >= q80_gap), 'oc', 1, 1.0),
        ("Top20% Gap (pre/post), open->+5d", lambda d: (~d['during_mkt']) & (d['gap'] >= q80_gap), 'oc', 5, 1.0),
        ("Top20% Gap (pre/post), open->+10d", lambda d: (~d['during_mkt']) & (d['gap'] >= q80_gap), 'oc', 10, 1.0),
        ("Top10% Gap (pre/post), open->+10d", lambda d: (~d['during_mkt']) & (d['gap'] >= q90_gap), 'oc', 10, 1.0),
        ("Bot20% Gap (long), open->+1d", lambda d: (~d['during_mkt']) & (d['gap'] <= q20_gap), 'oc', 1, 1.0),
        ("Bot20% Gap (long), open->+5d", lambda d: (~d['during_mkt']) & (d['gap'] <= q20_gap), 'oc', 5, 1.0),
        ("Bot20% Gap (long), open->+10d", lambda d: (~d['during_mkt']) & (d['gap'] <= q20_gap), 'oc', 10, 1.0),
    ]
    for name, fn, mode, H, sgn in tests:
        col = f'{mode}_{H}'
        for sname, part in [('DEV ', dev), ('TEST', tst)]:
            p = part[fn(part)]
            ret, r200, r10k, r100k = get_fwd(p['row_i'].to_numpy(), mode, H)
            ex = ret - p['rday'].map(ctrl[col]).to_numpy()
            print(" ", summarize(p['rday'], ex, r200, r10k, r100k, f"{sname} {name}", sign=sgn))
