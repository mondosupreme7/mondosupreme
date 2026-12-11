"""Study 4 variant definitions (daily). Each returns kwargs for s4lib.simulate (entry_sig, rank, exit_sig, N, k, max_pos, max_new)."""
import numpy as np, pandas as pd
import s4lib as L
c, h, l, c1, atr, vr, advd = L.c, L.h, L.l, L.c1, L.atr, L.vr, L.advd
logadv = np.log(advd.clip(lower=1))
def roc(n): return c / c.shift(n) - 1
def V1(rsi_th=10, k=2.5, N=5, max_pos=5, max_new=3):
    es = L.uni_stock & (c > L.sma200) & (L.rsi2 < rsi_th)
    return dict(entry_sig=es, rank=-L.rsi2 + 1e-3 * logadv, exit_sig=(c > L.sma5), N=N, k=k, max_pos=max_pos, max_new=max_new)
def V2(k=2.5, N=5, max_pos=5, max_new=3):
    dn3 = (c < c1) & (c1 < c.shift(2)) & (c.shift(2) < c.shift(3))
    es = L.uni_etf & (c > L.sma200) & dn3
    return dict(entry_sig=es, rank=-(c / c.shift(3) - 1), exit_sig=(c > h.shift(1)), N=N, k=k, max_pos=max_pos, max_new=max_new)
def V3(brk=55, exit_n=20, k=3.0, max_pos=5, max_new=3):
    es = L.uni_etf & (c > L.sma200) & (c > c.shift(1).rolling(brk).max())
    return dict(entry_sig=es, rank=roc(brk), exit_sig=(c < c.shift(1).rolling(exit_n).min()), N=None, k=k, max_pos=max_pos, max_new=max_new)
def V4(vr_min=1.5, exit_n=20, k=3.0, N=60, max_pos=10, max_new=3):
    es = L.uni_stock & (c1 >= 10) & (c > c.shift(1).rolling(252, min_periods=252).max()) & (vr >= vr_min)
    return dict(entry_sig=es, rank=roc(126), exit_sig=(c < c.shift(1).rolling(exit_n).min()), N=N, k=k, max_pos=max_pos, max_new=max_new)
def V5(gap_min=0.05, vr_min=3.0, k=3.0, N=20, max_pos=10, max_new=3):
    gap = L.o / c1 - 1
    es = L.uni_stock & (gap >= gap_min) & (vr >= vr_min) & (c >= L.o)
    return dict(entry_sig=es, rank=vr, exit_sig=pd.DataFrame(False, index=c.index, columns=c.columns), N=N, k=k, max_pos=max_pos, max_new=max_new)
VARS = {'V1_rsi2_stock_pullback': V1, 'V2_etf_3day_pullback': V2, 'V3_etf_donchian_trend': V3, 'V4_stock_52wk_high': V4, 'V5_event_gap_drift': V5}
def run(name, win, cost, **kw):
    return L.simulate(**VARS[name](**kw), win=win, cost=cost)
