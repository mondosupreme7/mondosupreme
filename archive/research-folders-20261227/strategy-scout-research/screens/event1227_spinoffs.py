
import os, json, pickle, time
import numpy as np
import pandas as pd

OUT = '/workspace/strategy-scout-research/screens/event1227'
df = pd.read_parquet(f'{OUT}/panel_lean.parquet')
ctrl5 = pd.read_parquet(f'{OUT}/ctrl_elig5.parquet')
ctrl1 = pd.read_parquet(f'{OUT}/ctrl_elig1.parquet')
f10 = pd.read_pickle(f'{OUT}/f10_mapped.pkl')

# Build episode summary table: ep, sym, first_date, first_row_i, last_row_i, n_bars
ep_arr = df['ep'].to_numpy()
change = np.flatnonzero(ep_arr[1:] != ep_arr[:-1])
ends = np.append(change, len(df) - 1)
starts = np.insert(change + 1, 0, 0)
ep_info = pd.DataFrame({
    'ep': df['ep'].iloc[starts].to_numpy(),
    'sym': df['sym'].iloc[starts].to_numpy(),
    'first_date': df['date'].iloc[starts].to_numpy(),
    'start_i': starts,
    'end_i': ends,
    'n_bars': ends - starts + 1,
})
ep_by_sym = {s: g for s, g in ep_info.groupby('sym')}

# 1. Match 10-12B filings to new-listing episodes (first_date within [-15, +365] days of f10_date)
matched = {} # ep -> dict
for _, r in f10.iterrows():
    fdt = pd.Timestamp(r['f10_date'])
    edt = pd.Timestamp(r['eff_date']) if pd.notna(r['eff_date']) else None
    for s in r['syms']:
        g = ep_by_sym.get(s)
        if g is None: continue
        for _, er in g.iterrows():
            fd = pd.Timestamp(er['first_date'])
            if fd < pd.Timestamp('2016-01-15'): continue # avoid left-censored episodes starting Jan 4, 2016
            if (fdt - pd.Timedelta(days=15)) <= fd <= (fdt + pd.Timedelta(days=365)):
                ep = er['ep']
                if ep not in matched:
                    matched[ep] = {
                        'ep': ep, 'sym': s, 'first_date': fd,
                        'start_i': int(er['start_i']), 'end_i': int(er['end_i']), 'n_bars': int(er['n_bars']),
                        'source': '10-12B', 'f10_date': fdt, 'eff_date': edt, 'name': r['name']
                    }

print(f"Matched 10-12B new-listing common-stock episodes (2016+): {len(matched)}")

# 2. Also add Alpaca corp_actions spin_offs whose new_symbol starts trading near ex_date
ca = json.load(open('/workspace/smallcap-universe/corp_actions.json'))
n_ca_added = 0
for x in ca.get('spin_offs', []):
    ns = (x.get('new_symbol') or '').replace('.', '-')
    exd = pd.Timestamp(x['ex_date']) if x.get('ex_date') else None
    if not ns or exd is None or exd < pd.Timestamp('2016-01-15'): continue
    g = ep_by_sym.get(ns)
    if g is None: continue
    for _, er in g.iterrows():
        fd = pd.Timestamp(er['first_date'])
        if fd < pd.Timestamp('2016-01-15'): continue
        if (exd - pd.Timedelta(days=20)) <= fd <= (exd + pd.Timedelta(days=20)):
            ep = er['ep']
            if ep not in matched:
                matched[ep] = {
                    'ep': ep, 'sym': ns, 'first_date': fd,
                    'start_i': int(er['start_i']), 'end_i': int(er['end_i']), 'n_bars': int(er['n_bars']),
                    'source': 'alpaca_ca', 'f10_date': pd.NaT, 'eff_date': exd, 'name': ns
                }
                n_ca_added += 1

sp_ev = pd.DataFrame(list(matched.values())).sort_values('first_date').reset_index(drop=True)
sp_ev['year'] = sp_ev['first_date'].dt.year
print(f"Added from Alpaca corp_actions spin_offs: {n_ca_added} -> Total unique spin-off episodes: {len(sp_ev)}")
print("By source:", sp_ev['source'].value_counts().to_dict())
print("By year (all common):", sp_ev['year'].value_counts().sort_index().to_dict())

# Exclude S&P 500 on first_date or day 15
ac_arr = df['a_close'].to_numpy(dtype=np.float64)
ao_arr = df['a_open'].to_numpy(dtype=np.float64)
cl_arr = df['close'].to_numpy(dtype=np.float64)
is_sp_arr = df['is_sp500'].to_numpy()
elig5_arr = df['elig5'].to_numpy()
elig1_arr = df['elig1'].to_numpy()
c200_arr = df['c_200'].to_numpy(dtype=np.float64)
c10k_arr = df['c_10k'].to_numpy(dtype=np.float64)
c100k_arr = df['c_100k'].to_numpy(dtype=np.float64)
dt_arr = df['date'].to_numpy()

# Also load raw volume on day 0..5 from spread_panel to compute day-0/first-5d dollar volume for Window A
sp_vol = pd.read_parquet('/workspace/smallcap-universe/spread_panel.parquet', columns=['ep','date','dv'])
sp_vol = sp_vol[sp_vol['ep'].isin(set(sp_ev['ep']))]
dv_first5 = sp_vol.sort_values(['ep','date']).groupby('ep').head(5).groupby('ep')['dv'].median().to_dict()
dv_day0 = sp_vol.sort_values(['ep','date']).groupby('ep').first()['dv'].to_dict()

sp_ev['is_sp500_d0'] = is_sp_arr[sp_ev['start_i'].to_numpy()]
sp_ev['cl_d0'] = cl_arr[sp_ev['start_i'].to_numpy()]
sp_ev['dv_d0'] = sp_ev['ep'].map(dv_day0)
sp_ev['dv_5d'] = sp_ev['ep'].map(dv_first5)
# Proxy cost for Window A (before 15-bar warmup): first valid c_10k (at bar_idx=15 if available, else 0.004 fallback)
def first_valid_cost(row, arr):
    s, e = row['start_i'], row['end_i']
    for i in range(s, min(s+25, e+1)):
        if np.isfinite(arr[i]): return arr[i]
    return np.nan

sp_ev['proxy_c200'] = sp_ev.apply(lambda r: first_valid_cost(r, c200_arr), axis=1)
sp_ev['proxy_c10k'] = sp_ev.apply(lambda r: first_valid_cost(r, c10k_arr), axis=1)
sp_ev['proxy_c100k'] = sp_ev.apply(lambda r: first_valid_cost(r, c100k_arr), axis=1)

# Non-S&P500 filter
sp_nonsp = sp_ev[~sp_ev['is_sp500_d0']].copy()
print(f"Non-S&P500 spin-offs: {len(sp_nonsp)} (dev 16-20: {(sp_nonsp['year']<=2020).sum()}, test 21+: {(sp_nonsp['year']>=2021).sum()})")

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
    tmean = float(np.mean(np.sort(ex)[:-k_trim])) if n > k_trim else mean
    med = float(np.median(ex))
    daily = pd.Series(ex).groupby(dates).mean()
    n_days = len(daily)
    t_day = float(daily.mean() / (daily.std(ddof=1) / np.sqrt(n_days))) if n_days > 1 and daily.std(ddof=1) > 0 else np.nan
    mde_ir = 2.80 / np.sqrt(n_days) if n_days > 0 else np.nan
    cs10 = float(np.mean(rt10k) / 2.0)
    cs200 = float(np.mean(rt200) / 2.0)
    cs100 = float(np.mean(rt100k) / 2.0)
    net10 = mean - float(np.mean(rt10k))
    net10_a = mean - 1.5 * float(np.mean(rt10k))
    net10_b = mean - 2.0 * float(np.mean(rt10k))
    yrs = dates.dt.year
    m1619 = yrs.between(2016, 2019)
    m20 = (yrs == 2020)
    diag = ""
    if m1619.any() or m20.any():
        v1619 = f"{np.mean(ex[m1619])*100:+.2f}%(n={m1619.sum()})" if m1619.any() else "n=0"
        v20 = f"{np.mean(ex[m20])*100:+.2f}%(n={m20.sum()})" if m20.any() else "n=0"
        diag = f" | 16-19[FLAG]:{v1619} 2020:{v20}"
    return (f"{label}: n={n} d={n_days} MDE_IR={mde_ir:.3f} | "
            f"mean={mean*100:+.3f}% trim1%={tmean*100:+.3f}% med={med*100:+.3f}% t_d={t_day:+.2f} | "
            f"cost/s(200/10k/100k)={cs200*100:.3f}/{cs10*100:.3f}/{cs100*100:.3f}% | "
            f"net10k(b/1.5x/2x)={net10*100:+.3f}/{net10_a*100:+.3f}/{net10_b*100:+.3f}%{diag}")

# --- WINDOW A: First 1-10 trading days (day0 close >= $5, day0 dv >= $5M / $1M; proxy cost from first valid CS20) ---
for tag, dv_min, ctrl in [('PRIMARY $5M (day0 dv)', 5e6, ctrl5), ('SENSITIVITY $1M (day0 dv)', 1e6, ctrl1)]:
    sub = sp_nonsp[(sp_nonsp['cl_d0'] >= 5.0) & (sp_nonsp['dv_d0'] >= dv_min)].copy()
    dev = sub[sub['year'].between(2016, 2020)]
    tst = sub[sub['year'] >= 2021]
    print(f"\n--- Spin-offs Window A [{tag}]: total n={len(sub)}, dev n={len(dev)}, test n={len(tst)} ---")
    for mode, H, sgn, desc in [
        ('oc', 1, 1.0, 'Day0 open->Day0 close (long)'),
        ('oc', 5, 1.0, 'Day0 open->+5d close (long)'),
        ('oc', 10, 1.0, 'Day0 open->+10d close (long)'),
        ('cc', 1, 1.0, 'Day0 close->+1d close (long)'),
        ('cc', 5, 1.0, 'Day0 close->+5d close (long)'),
        ('cc', 10, 1.0, 'Day0 close->+10d close (long)'),
        ('cc', 5, -1.0, 'Day0 close->+5d close (SHORT)'),
        ('cc', 10, -1.0, 'Day0 close->+10d close (SHORT)'),
    ]:
        col = f'{mode}_{H}'
        for sname, part in [('DEV ', dev), ('TEST', tst)]:
            si = part['start_i'].to_numpy()
            ei = part['end_i'].to_numpy()
            if mode == 'cc':
                xi = np.minimum(si + H, ei)
                ret = ac_arr[xi] / ac_arr[si] - 1.0
            else:
                xi = np.minimum(si + (H - 1), ei)
                ret = ac_arr[xi] / ao_arr[si] - 1.0
            ex = ret - part['first_date'].map(ctrl[col]).to_numpy()
            r200 = 2.0 * part['proxy_c200'].to_numpy()
            r10k = 2.0 * part['proxy_c10k'].to_numpy()
            r100k = 2.0 * part['proxy_c100k'].to_numpy()
            print(" ", summarize(part['first_date'], ex, r200, r10k, r100k, f"{sname} {desc}", sign=sgn))

# --- WINDOW B: Post-spin index-selling / rebound windows (enter at bar_idx K = 15, 20 -> exact PREREG elig & costs!) ---
# Also test K = 5, 10 using proxy cost if <15 bars
for tag, ecol, dv_min, ctrl in [('PRIMARY $5M', 'elig5', 5e6, ctrl5), ('SENSITIVITY $1M', 'elig1', 1e6, ctrl1)]:
    print(f"\n--- Spin-offs Window B (Post-spin rebound) [{tag}] ---")
    for K in [5, 10, 15, 20]:
        # build entry rows at start_i + K
        valid_k = sp_nonsp[sp_nonsp['n_bars'] > K + 1].copy()
        ent_i = valid_k['start_i'].to_numpy() + K
        ent_dt = pd.to_datetime(dt_arr[ent_i])
        if K >= 15:
            ok = (elig5_arr[ent_i] if ecol == 'elig5' else elig1_arr[ent_i])
            c200_in, c10k_in, c100k_in = c200_arr[ent_i], c10k_arr[ent_i], c100k_arr[ent_i]
        else:
            ok = (~is_sp_arr[ent_i]) & (cl_arr[ent_i - 1] >= 5.0) & (valid_k['dv_5d'].to_numpy() >= dv_min)
            c200_in, c10k_in, c100k_in = valid_k['proxy_c200'].to_numpy(), valid_k['proxy_c10k'].to_numpy(), valid_k['proxy_c100k'].to_numpy()
        valid_k = valid_k[ok].copy()
        valid_k['ent_i'] = ent_i[ok]
        valid_k['ent_dt'] = ent_dt[ok]
        valid_k['c200_in'] = c200_in[ok]
        valid_k['c10k_in'] = c10k_in[ok]
        valid_k['c100k_in'] = c100k_in[ok]
        valid_k['ent_yr'] = valid_k['ent_dt'].dt.year
        dev = valid_k[valid_k['ent_yr'].between(2016, 2020)]
        tst = valid_k[valid_k['ent_yr'] >= 2021]
        print(f"  Entry Day+{K}: total n={len(valid_k)}, dev n={len(dev)}, test n={len(tst)}")
        for H in [5, 10]:
            col = f'cc_{H}'
            for sname, part in [('DEV ', dev), ('TEST', tst)]:
                si = part['ent_i'].to_numpy()
                ei = part['end_i'].to_numpy()
                xi = np.minimum(si + H, ei)
                ret = ac_arr[xi] / ac_arr[si] - 1.0
                ex = ret - part['ent_dt'].map(ctrl[col]).to_numpy()
                if K >= 15:
                    r200 = part['c200_in'].to_numpy() + c200_arr[xi]
                    r10k = part['c10k_in'].to_numpy() + c10k_arr[xi]
                    r100k = part['c100k_in'].to_numpy() + c100k_arr[xi]
                else:
                    r200 = 2.0 * part['c200_in'].to_numpy()
                    r10k = 2.0 * part['c10k_in'].to_numpy()
                    r100k = 2.0 * part['c100k_in'].to_numpy()
                print("   ", summarize(part['ent_dt'], ex, r200, r10k, r100k, f"{sname} Day+{K} close->+{H}d"))
