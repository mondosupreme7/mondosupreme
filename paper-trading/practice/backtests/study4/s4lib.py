"""Study 4 engine: daily-bar signal -> next-open entry portfolio simulator (long only), costs, stats. Paper only, not advice."""
import numpy as np, pandas as pd, json, re
from datetime import date
STUDY = '/workspace/strategy-audit/paper-trading/practice/backtests/study4'
W = {'dev': (date(2024, 6, 3), date(2025, 6, 30)), 'test': (date(2025, 7, 1), date(2026, 11, 30))}
ETF = json.load(open(f'{STUDY}/etf_list.json'))
X = pd.read_pickle(f'{STUDY}/panel4.pkl'); P = X['P']; OK = X['ok']; S = X['sessions']
assets = {x['symbol']: x for x in json.load(open('/workspace/dt-backtest/data/assets.json'))}
ETFRE = re.compile(r'\b(ETF|ETN|Fund|ProShares|iShares|SPDR|Invesco|Vanguard|Direxion|WisdomTree|VanEck|Global X|ARK|Trust Units?)\b', re.I)
o0, h0, l0, c0, v0 = [P[k] for k in 'ohlcv']
adv_all = v0.shift(1).rolling(63, min_periods=40).mean() * c0.shift(1)
liq_any = ((adv_all >= 50e6) & (c0.shift(1) >= 5))[[s for s in c0.columns]].loc[[d for d in S if d >= date(2024, 6, 3)]].any()
cols = [s for s in c0.columns if OK.get(s) and (liq_any.get(s, False) or s in ETF)]
o, h, l, c, v = [x[cols] for x in (o0, h0, l0, c0, v0)]
cols = list(c.columns); J = {s: i for i, s in enumerate(cols)}
O, H, L, C, V = o.values, h.values, l.values, c.values, v.values
c1 = c.shift(1)
advd = (v.shift(1).rolling(63, min_periods=40).mean() * c1)      # point-in-time: volume of prior 63 sessions x prior close
vr = v / v.shift(1).rolling(63, min_periods=40).mean()           # today's volume vs prior-63 mean
tr = pd.concat([(h - l), (h - c1).abs(), (l - c1).abs()]).groupby(level=0).max() if False else np.maximum(h - l, np.maximum((h - c1).abs(), (l - c1).abs()))
atr = tr.ewm(alpha=1 / 14, adjust=False, min_periods=14).mean()
sma200, sma5 = c.rolling(200, min_periods=200).mean(), c.rolling(5).mean()
def rsi(n):
    d = c.diff(); up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False, min_periods=n).mean(); dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))
rsi2 = rsi(2)
is_etf_name = pd.Series({s: bool(ETFRE.search(assets.get(s, {}).get('name') or '')) or s in ETF for s in cols})
uni_liq = ((advd >= 50e6) & (c1 >= 5))
uni_stock = uni_liq & (~is_etf_name).values[None, :]
uni_etf = uni_liq & pd.Series({s: s in ETF for s in cols}).values[None, :]
sidx = {d: i for i, d in enumerate(S)}

def simulate(entry_sig, rank, exit_sig, N, k, max_pos, max_new, win, cost):
    """entry_sig/exit_sig: bool DataFrames (signal known at close of day t). Entry at open t+1; exit_sig -> exit next open;
    time exit at close of Nth session (entry day = 1); stop = entry open - k*ATR(t) (gap-through fills at open). Returns trades DataFrame."""
    a, b = W[win]; ia = min(i for i, d in enumerate(S) if d >= a); ib = max(i for i, d in enumerate(S) if d <= b)
    ES, XS, RK, AT = entry_sig.values, exit_sig.values, rank.values, atr.values
    pos = []; trades = []; pend = set()
    last = len(S) - 1
    def close_pos(p, i, px, why):
        fill = px * (1 - cost); r = (fill - p['fill']) / p['risk']
        trades.append(dict(entry_date=str(S[p['i']]), exit_date=str(S[i]), symbol=cols[p['j']], entry=p['fill'], stop=p['stop'], exit=fill, exitReason=why, hold=i - p['i'] + 1, r=r))
    for i in range(ia, last + 1):
        # 1. exits flagged at prior close -> this open
        keep = []
        for p in pos:
            if id(p) in pend:
                if np.isnan(O[i, p['j']]): keep.append(p); continue
                close_pos(p, i, O[i, p['j']], 'signal exit'); pend.discard(id(p))
            else: keep.append(p)
        pos = keep
        # 2. entries (signals from i-1), only while entry date within window
        if i <= ib and i >= 1:
            sig = np.nonzero(ES[i - 1])[0]
            if len(sig):
                held = {p['j'] for p in pos}
                order = sig[np.argsort(-RK[i - 1, sig], kind='stable')]
                new = 0
                for j in order:
                    if len(pos) >= max_pos or new >= max_new: break
                    if j in held or np.isnan(O[i, j]) or np.isnan(AT[i - 1, j]) or AT[i - 1, j] <= 0: continue
                    raw = O[i, j]; stop = raw - k * AT[i - 1, j]
                    if stop <= 0: continue
                    fill = raw * (1 + cost); pos.append(dict(i=i, j=j, fill=fill, stop=stop, risk=fill - stop)); new += 1
        # 3. stops, time exits, exit signals
        keep = []
        for p in pos:
            j = p['j']
            if np.isnan(C[i, j]): keep.append(p); continue
            if i > p['i'] and O[i, j] <= p['stop']: close_pos(p, i, O[i, j], 'stop gap-through'); continue
            if L[i, j] <= p['stop']: close_pos(p, i, p['stop'], 'stop'); continue
            if N and i - p['i'] + 1 >= N: close_pos(p, i, C[i, j], 'time'); continue
            if i == last: close_pos(p, i, C[i, j], 'end of data'); continue
            if XS[i, j]: pend.add(id(p))
            keep.append(p)
        pos = keep
        if not pos and i > ib: break
    return pd.DataFrame(trades)

def qtr(dt): d = date.fromisoformat(dt); return f'{d.year}Q{(d.month - 1) // 3 + 1}'
def sessions_in(win): a, b = W[win]; return [str(d) for d in S if a <= d <= b]
def boot_cluster(t, win, B=10000, seed=20261210):
    rng = np.random.default_rng(seed); ss = sessions_in(win)
    per = t.groupby('entry_date')['r'].agg(['sum', 'count']).reindex(ss, fill_value=0)
    s, n = per['sum'].values, per['count'].values
    idx = rng.integers(0, len(s), size=(B, len(s))); Sm, N = s[idx].sum(1), n[idx].sum(1); m = Sm[N > 0] / N[N > 0]
    return float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5)), float((m <= 0).mean())
def boot_block(t, win, blk=10, B=5000, seed=20261211):
    rng = np.random.default_rng(seed); ss = sessions_in(win)
    per = t.groupby('entry_date')['r'].agg(['sum', 'count']).reindex(ss, fill_value=0); s, n = per['sum'].values, per['count'].values
    T = len(s); nb = int(np.ceil(T / blk)); st = rng.integers(0, T - blk + 1, size=(B, nb))
    ix = (st[:, :, None] + np.arange(blk)[None, None, :]).reshape(B, -1)[:, :T]
    Sm, N = s[ix].sum(1), n[ix].sum(1); m = Sm[N > 0] / N[N > 0]
    return float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))
def summarize(t5, t10, win, full=True):
    allq = sorted({qtr(d) for d in sessions_in(win)})
    rec = dict(n5=len(t5), n10=len(t10))
    if len(t5) == 0: return rec
    w = t5[t5.r > 0.05].r; ls = t5[t5.r < -0.05].r
    lo, hi, p1 = boot_cluster(t5, win); blo, bhi = boot_block(t5, win)
    qs = {k: dict(n=int(len(g)), expR=round(g.r.mean(), 4)) for k, g in t5.assign(q=t5.entry_date.map(qtr)).groupby('q')}
    pos = sum(1 for k in allq if qs.get(k, {}).get('expR', 0) > 0)
    rec.update(winPct=round(100 * len(w) / len(t5), 1), avgWinR=round(w.mean(), 3) if len(w) else None, avgLossR=round(ls.mean(), 3) if len(ls) else None,
               expR5=round(t5.r.mean(), 4), expR10=round(t10.r.mean(), 4) if len(t10) else None, ci95_day=[round(lo, 4), round(hi, 4)], pBoot1sided=p1,
               ci95_block10=[round(blo, 4), round(bhi, 4)], sumR=round(t5.r.sum(), 1), avgHold=round(t5.hold.mean(), 2), tradeDays=int(t5.entry_date.nunique()),
               posQuarters=f'{pos}/{len(allq)}', byQuarter=qs, byExit={k: dict(n=int(len(g)), expR=round(g.r.mean(), 3)) for k, g in t5.groupby('exitReason')})
    z = rec['expR5'] / (((hi - lo) / 3.92) or np.nan); rec['z_normal'] = round(float(z), 3)
    rec['checks'] = {'n>=150': len(t5) >= 150, 'expR>=+0.20 @0.05%': rec['expR5'] >= 0.20, 'CI low>0 @0.05%': lo > 0,
                     'expR>0 @0.10%': (rec['expR10'] or -1) > 0, f'positive quarters {pos}/{len(allq)} (most)': pos > len(allq) / 2}
    rec['PASS'] = all(rec['checks'].values()); rec['reaches_0.10R'] = rec['expR5'] >= 0.10
    return rec
