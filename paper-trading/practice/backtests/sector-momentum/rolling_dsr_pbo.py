import pandas as pd, numpy as np, json, itertools
from scipy.stats import norm, skew, kurtosis

M = pd.read_csv('monthly_returns.csv', index_col=0, parse_dates=True)
M = M[M.index >= '2001-07-01']
# monthly tbill
import sm_lib as L
px, op, irx, bil = L.load_yahoo()
cash = L.tbill_daily(px.index, irx, bil, 'irx')
rf = L.monthly(cash).reindex(M.index).fillna(0)

def cagr(m):
    return (np.prod(1 + m.values)) ** (12 / len(m)) - 1

roll = {}
for cost in ['0.0005', '0.0010']:
    spy = M['SPY_SPY_0.0005']
    for name in ['U11_A', 'U11_B', 'U11_C_hysteresis', 'U11_C_asym', 'U10_A', 'U10_B', 'U10_C_hysteresis']:
        col = name + '_' + cost
        x = M[col]
        rows = []
        for i in range(60, len(M) + 1):
            w = x.iloc[i-60:i]; s = spy.iloc[i-60:i]
            rows.append((M.index[i-1], cagr(w), cagr(s)))
        R = pd.DataFrame(rows, columns=['end', 'c', 'spy'])
        roll['%s_%s' % (name, cost)] = dict(windows=len(R), min=R.c.min(), median=R.c.median(), max=R.c.max(),
            pct_beat_spy=float((R.c > R.spy).mean()), first_end=str(R.end.iloc[0].date()), last_end=str(R.end.iloc[-1].date()))
print('ROLLING 5y (60-month windows, step 1 month)')
for k, v in roll.items():
    print('%-28s n=%d min %.2f%% med %.2f%% max %.2f%% beat SPY %.1f%%  (%s..%s)' % (k, v['windows'], v['min']*100, v['median']*100, v['max']*100, v['pct_beat_spy']*100, v['first_end'], v['last_end']))
json.dump(roll, open('rolling5y.json', 'w'), indent=1, default=float)

# ---------- DSR ----------
def sr(x): return x.mean() / x.std(ddof=1)
EM = 0.5772156649
def sr0(N, V):
    return np.sqrt(V) * ((1 - EM) * norm.ppf(1 - 1.0 / N) + EM * norm.ppf(1 - 1.0 / (N * np.e)))
def dsr(x, N, V):
    s = sr(x); T = len(x); g3 = skew(x); g4 = kurtosis(x, fisher=False)
    s0 = sr0(N, V)
    z = (s - s0) * np.sqrt(T - 1) / np.sqrt(1 - g3 * s + (g4 - 1) / 4 * s ** 2)
    return dict(sr_m=s, sr_ann=s*np.sqrt(12), T=T, skew=g3, kurt=g4, sr0=s0, dsr=float(norm.cdf(z)), psr0=float(norm.cdf(s*np.sqrt(T-1)/np.sqrt(1-g3*s+(g4-1)/4*s**2))))

# trial Sharpe pool: logged sector/Donchian trials. Sector variants from Stock Trader monthly file (excess over tbill).
ST = pd.read_csv('/workspace/backtest-rigor/monthly_returns_variants.csv', index_col=0, parse_dates=True)
rf_st = rf.reindex(ST.index).fillna(0)
pool = {}
for c in ST.columns:
    pool[c] = sr((ST[c] - rf_st).dropna())
print('\nTrial Sharpe pool (monthly, excess over T-bills):')
for k, v in pool.items(): print('  %-55s %.4f' % (k, v))
# Donchian: only summary stats in study; estimate Sharpe from? Not available as series. Use sector pool variance as proxy and note.
V_sector_all = float(np.var(list(pool.values()), ddof=1))
sect_only = {k: v for k, v in pool.items() if k != 'SPY buy&hold'}
V_sector = float(np.var(list(sect_only.values()), ddof=1))
print('V sector variants incl SPY', V_sector_all, 'excl SPY', V_sector)

res = {}
for label, col in [('B', 'U11_B_0.0005'), ('C', 'U11_C_hysteresis_0.0005'), ('A', 'U11_A_0.0005'),
                   ('B_U10', 'U10_B_0.0005'), ('C_U10', 'U10_C_hysteresis_0.0005'), ('A_U10', 'U10_A_0.0005'),
                   ('B_10bp', 'U11_B_0.0010'), ('C_10bp', 'U11_C_hysteresis_0.0010'), ('A_10bp', 'U11_A_0.0010')]:
    x = (M[col] - rf).dropna()
    res[label] = {}
    for N in [3, 4, 9, 15, 18]:
        res[label][N] = dsr(x, N, V_sector_all)
    d = res[label][3]
    print('\n%s excess SR monthly %.4f ann %.3f T %d skew %.2f kurt %.2f PSR0 %.3f' % (label, d['sr_m'], d['sr_ann'], d['T'], d['skew'], d['kurt'], d['psr0']))
    for N in [3, 4, 9, 15, 18]:
        print('   N=%d SR0 %.4f DSR %.3f' % (N, res[label][N]['sr0'], res[label][N]['dsr']))
    # raw returns
    xr = M[col].dropna()
    print('   raw-return DSR N=15 %.3f' % dsr(xr, 15, float(np.var([sr(ST[c]) for c in ST.columns], ddof=1)))['dsr'])

# ---------- PBO via CSCV ----------
def pbo(mat, S=16, metric='sharpe'):
    T, N = mat.shape
    # trim to multiple of S
    cut = T - T % S
    mat = mat[T - cut:]
    blocks = np.array_split(np.arange(cut), S)
    logits = []; oos_loss = 0; isl = []; oosl = []; cnt = 0
    for comb in itertools.combinations(range(S), S // 2):
        is_idx = np.concatenate([blocks[b] for b in comb])
        oos_idx = np.concatenate([blocks[b] for b in range(S) if b not in comb])
        A = mat[is_idx]; B = mat[oos_idx]
        def perf(Z):
            if metric == 'sharpe':
                return Z.mean(0) / Z.std(0, ddof=1)
            return Z.mean(0)
        pa = perf(A); pb = perf(B)
        nstar = int(np.argmax(pa))
        rank = (pb < pb[nstar]).sum() + 1 + 0.5 * ((pb == pb[nstar]).sum() - 1)  # 1 = worst
        w = rank / (N + 1)
        logits.append(np.log(w / (1 - w)))
        oos_loss += pb[nstar] < 0
        isl.append(pa[nstar]); oosl.append(pb[nstar]); cnt += 1
    logits = np.array(logits)
    slope = np.polyfit(isl, oosl, 1)[0]
    return dict(pbo=float((logits <= 0).mean()), combos=cnt, p_oos_loss=oos_loss / cnt, slope=float(slope), rows=cut)

pbo_res = {}
for un in ['U11', 'U10']:
  for cost in ['0.0005', '0.0010']:
    cols = ['%s_A_%s' % (un, cost), '%s_B_%s' % (un, cost), '%s_C_hysteresis_%s' % (un, cost), 'SPY_SPY_0.0005']
    for basis in ['excess', 'raw']:
        X = M[cols].copy()
        if basis == 'excess':
            X = X.sub(rf, axis=0)
        X = X.dropna().values
        for S in [16, 10]:
            r = pbo(X, S)
            key = '%s_%s_%s_S%d' % (un, cost, basis, S)
            pbo_res[key] = r
            print('PBO', key, 'pbo %.3f combos %d p(oos loss) %.3f slope %.2f rows %d' % (r['pbo'], r['combos'], r['p_oos_loss'], r['slope'], r['rows']))
json.dump(dict(dsr=res, pbo=pbo_res, V_trials=V_sector_all, trial_pool=pool), open('dsr_pbo.json', 'w'), indent=1, default=float)
