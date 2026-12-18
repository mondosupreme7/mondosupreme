"""Independent rebuild of the monthly Long Top-3 12-1 sector-momentum sleeve (paper only).

Written from scratch for this rebuild; does not import or copy Stock Trader's scripts.
Data: Yahoo v8 daily adjclose (full history) + Robinhood read-only daily historicals (cross-check).
"""
import json, os, sys, datetime as dt
import numpy as np, pandas as pd
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, 'data')
ET = ZoneInfo('America/New_York')
LAST_COMPLETE = pd.Timestamp('2026-12-17')   # 2026-12-18 bar was still trading when pulled

U11 = ['QQQ', 'IWM', 'XLB', 'XLE', 'XLF', 'XLI', 'XLK', 'XLP', 'XLU', 'XLV', 'XLY']   # task universe
U10 = ['QQQ', 'IWM', 'XLK', 'XLF', 'XLE', 'XLV', 'XLI', 'XLY', 'XLP', 'XLU']         # Stock Trader's U10 (no XLB)


def yahoo(sym, field='adj'):
    fn = os.path.join(DATA, 'yahoo_%s.json' % sym.replace('^', '%5E'))
    r = json.load(open(fn))['chart']['result'][0]
    q = r['indicators']['quote'][0]
    a = r['indicators'].get('adjclose', [{}])[0].get('adjclose')
    idx = pd.to_datetime([dt.datetime.fromtimestamp(t, ET).date() for t in r['timestamp']])
    if field == 'adj':
        vals = [x if x is not None else y for x, y in zip(a, q['close'])]
    else:
        vals = q[field]
    s = pd.Series(vals, index=idx, dtype=float)
    return s[~s.index.duplicated(keep='last')].dropna()


def load_yahoo():
    syms = ['SPY'] + U11
    px = pd.DataFrame({s: yahoo(s, 'adj') for s in syms})
    op = pd.DataFrame({s: yahoo(s, 'open') for s in syms})
    # open adjusted by the same factor as close (adjclose/close)
    fac = pd.DataFrame({s: yahoo(s, 'adj') / yahoo(s, 'close') for s in syms})
    op = op * fac
    irx = yahoo('^IRX', 'close')
    bil = yahoo('BIL', 'adj')
    px = px[px.index <= LAST_COMPLETE]
    px = px[px['SPY'].notna()]
    return px, op.reindex(px.index), irx, bil.reindex(px.index)


def month_end_dates(index):
    s = pd.Series(index, index=index)
    return pd.DatetimeIndex(s.groupby([index.year, index.month]).max().values)


def tbill_daily(px_index, irx, bil, proxy='irx'):
    """Daily cash return credited on each trading day. ^IRX: prior close yield (%), /100/252.
    BIL: BIL adjusted-close daily return (from 2007-05-30); before that ^IRX."""
    irx_d = (irx.reindex(px_index).ffill().shift(1) / 100.0) / 252.0
    irx_d = irx_d.fillna(0.0)
    if proxy == 'irx':
        return irx_d
    if proxy == 'zero':
        return pd.Series(0.0, index=px_index)
    bil_d = bil.pct_change()
    out = irx_d.copy()
    m = bil_d.notna()
    out[m] = bil_d[m]
    return out


def simulate(px, cash_d, universe, variant, cost=0.0005, top=3, look=(12, 1),
             band=0.02, band_def='hysteresis', exec_mode='close', opens=None,
             gate_lag=0, start_offset=0, tbill_in_gate_cost=False, gate_signal=None):
    """Monthly simulation on daily bars.

    Decision at month-end close t (last trading day of month). Holdings run from close t to close t+1.
    exec_mode 'close': trade at close t.  'next_open': trade at next day's open (old holdings earn close->open).
    Momentum: P(month-end i-look[1]) / P(month-end i-look[0]) - 1.
    variant: 'A' ungated; 'B' hold only if SPY close > SMA200 at t; 'C' band.
    band_def 'hysteresis' (Stock Trader): exit to T-bills only if SPY < SMA*(1-band); re-enter only if SPY > SMA*(1+band);
        otherwise keep prior state.
    band_def 'asym': invested while SPY >= SMA; once out, re-enter only when SPY >= SMA*(1+band).
    gate_lag: evaluate gate on the close gate_lag trading days before t.
    gate_signal: optional boolean Series (diagnostic only); for B, invested when gate_signal is True.
    Returns daily equity-return series and monthly records.
    """
    idx = px.index
    me = month_end_dates(idx)
    sma200 = px['SPY'].rolling(200, min_periods=200).mean()
    cols = list(universe)
    w = pd.Series(0.0, index=cols)      # current weights (drifted), sum <= 1; rest cash
    cash_w = 1.0
    state_on = None                     # for C
    daily = []
    recs = []
    pos_of = {d: k for k, d in enumerate(idx)}
    me_list = list(me)
    pending = None
    for i in range(len(me_list) - 1):
        t = me_list[i]
        k = pos_of[t]
        if i < look[0] + start_offset:
            continue
        if pd.isna(sma200.loc[t]):
            continue
        # momentum
        p_recent = px.loc[me_list[i - look[1]], cols]
        p_back = px.loc[me_list[i - look[0]], cols]
        mom = (p_recent / p_back - 1.0).dropna()
        mom = mom[[u for u in mom.index if pd.notna(px.loc[t, u])]]
        if len(mom) < top:
            continue
        rank = mom.sort_values(ascending=False, kind='mergesort')
        base = pd.Series(0.0, index=cols)
        base[list(rank.index[:top])] = 1.0 / top
        # gate
        gt = idx[k - gate_lag]
        c = px['SPY'].loc[gt]; m = sma200.loc[gt]
        if variant == 'A':
            on = True
        elif variant == 'B':
            on = bool(gate_signal.loc[gt]) if gate_signal is not None else bool(c > m)
        elif variant == 'C':
            if band_def == 'hysteresis':
                if state_on is None:
                    state_on = bool(c > m)
                elif state_on and c < m * (1 - band):
                    state_on = False
                elif (not state_on) and c > m * (1 + band):
                    state_on = True
                on = state_on
            elif band_def == 'asym':
                if state_on is None:
                    state_on = bool(c >= m)
                elif state_on and c < m:
                    state_on = False
                elif (not state_on) and c >= m * (1 + band):
                    state_on = True
                on = state_on
        else:
            raise ValueError(variant)
        tgt = base if on else pd.Series(0.0, index=cols)
        t2 = me_list[i + 1]
        k2 = pos_of[t2]
        # --- execute
        if exec_mode == 'close':
            turn = float((tgt - w).abs().sum() + abs((1 - tgt.sum()) - cash_w)) if tbill_in_gate_cost else float((tgt - w).abs().sum())
            w = tgt.copy(); cash_w = 1 - tgt.sum()
            # cost charged at t
            daily.append((t, -cost * turn, 'cost'))
            start_k = k
        elif exec_mode == 'next_open':
            # old holdings earn close t -> open t+1
            d1 = idx[k + 1]
            g_co = (opens.loc[d1, cols] / px.loc[t, cols]).fillna(1.0)
            r = float((w * (g_co - 1)).sum())
            val_assets = w * g_co
            tot = float(val_assets.sum()) + cash_w   # cash earns ~0 overnight (ignored)
            w = val_assets / tot; cash_w = cash_w / tot
            daily.append((d1, r, 'overnight'))
            turn = float((tgt - w).abs().sum() + abs((1 - tgt.sum()) - cash_w))
            w = tgt.copy(); cash_w = 1 - tgt.sum()
            daily.append((d1, -cost * turn, 'cost'))
            start_k = k + 1
            # intraday open->close of d1 with new holdings
            g_oc = (px.loc[d1, cols] / opens.loc[d1, cols]).fillna(1.0)
            rr = float((w * (g_oc - 1)).sum()) + cash_w * float(cash_d.loc[d1])
            va = w * g_oc; cc = cash_w * (1 + float(cash_d.loc[d1])); tot = float(va.sum()) + cc
            w = va / tot; cash_w = cc / tot
            daily.append((d1, rr, 'ret'))
        # --- hold daily to t2
        for kk in range(start_k + 1, k2 + 1):
            d = idx[kk]; p = idx[kk - 1]
            g = (px.loc[d, cols] / px.loc[p, cols]).fillna(1.0)
            cr = float(cash_d.loc[d])
            rr = float((w * (g - 1)).sum()) + cash_w * cr
            va = w * g; cc = cash_w * (1 + cr); tot = float(va.sum()) + cc
            if tot > 0:
                w = va / tot; cash_w = cc / tot
            daily.append((d, rr, 'ret'))
        recs.append(dict(decision=t, end=t2, on=on, picks=','.join(rank.index[:top]), turn=turn))
    dd = pd.DataFrame(daily, columns=['date', 'x', 'kind'])
    # combine multiple entries on same date multiplicatively
    ret = dd.groupby('date')['x'].apply(lambda v: float(np.prod(1 + v.values) - 1)).sort_index()
    return ret, pd.DataFrame(recs)


def spy_bh(px, cost=0.0005):
    return px['SPY'].pct_change().dropna()


def monthly(ret):
    g = (1 + ret).groupby([ret.index.year, ret.index.month]).prod() - 1
    ends = pd.Series(ret.index, index=ret.index).groupby([ret.index.year, ret.index.month]).max()
    g.index = pd.to_datetime(ends.values)
    return g


def stats(ret, rf_monthly=None, start=None, end=None):
    x = ret.copy()
    if start is not None:
        x = x[x.index >= pd.Timestamp(start)]
    if end is not None:
        x = x[x.index <= pd.Timestamp(end)]
    m = monthly(x)
    yrs = len(m) / 12.0
    eq_m = (1 + m).cumprod()
    cagr = eq_m.iloc[-1] ** (1 / yrs) - 1
    mdd_m = float((eq_m / eq_m.cummax() - 1).min())
    eq_d = (1 + x).cumprod()
    mdd_d = float((eq_d / eq_d.cummax() - 1).min())
    if rf_monthly is not None:
        ex = m - rf_monthly.reindex(m.index).fillna(0.0)
    else:
        ex = m
    sharpe = float(ex.mean() / ex.std(ddof=1) * np.sqrt(12))
    return dict(n_months=len(m), first=str(m.index[0].date()), last=str(m.index[-1].date()),
                cagr=float(cagr), maxdd_monthly=mdd_m, maxdd_daily=mdd_d, sharpe=sharpe,
                vol=float(m.std(ddof=1) * np.sqrt(12)))
