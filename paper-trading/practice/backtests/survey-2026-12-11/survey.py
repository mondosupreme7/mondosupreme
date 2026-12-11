import os
"""Scorer for PREREGISTRATION-survey-2026-12-11.md. Paper/simulated only, not advice. One run on the holdout.
S1 GEM dual momentum (allocation), S2 RSI(2) ETF pullback, S3 turn-of-month. Yahoo adjusted daily, data end 2023-12-29."""
import hashlib, json, sys
from pathlib import Path
import numpy as np, pandas as pd
R2 = os.environ.get('R2_DIR', os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'round2'))  # round-2 helpers (r2lib, etf_trend)
sys.path.insert(0, R2)
from r2lib import clustered_ci, corwin_schultz  # noqa
from etf_trend import sharpe, mdd, evaluate      # noqa  (block 21, 10k reps, seed 20261214)

HERE = Path(__file__).resolve().parent
HOLD = ('2011-01-01', '2023-12-31')
COSTS = {'c05': 0.0005, 'c10': 0.0010}
ETF4 = ['SPY', 'QQQ', 'IWM', 'DIA']
RAW = pd.read_pickle(HERE / 'yahoo_daily.pkl')
assert RAW.index.max() < pd.Timestamp('2024-01-01')


def bars(t):
    d = RAW[t][['Open', 'High', 'Low', 'Close']].dropna().copy(); d.columns = ['o', 'h', 'l', 'c']
    pc = d.c.shift(1)
    tr = pd.concat([d.h - d.l, (d.h - pc).abs(), (d.l - pc).abs()], axis=1).max(axis=1)
    d['atr'] = tr.ewm(alpha=1 / 14, adjust=False).mean()
    ch = d.c.diff(); up = ch.clip(lower=0).ewm(alpha=0.5, adjust=False).mean(); dn = (-ch.clip(upper=0)).ewm(alpha=0.5, adjust=False).mean()
    d['rsi2'] = 100 - 100 / (1 + up / dn.replace(0, np.nan)); d.loc[dn == 0, 'rsi2'] = 100
    for n in (3, 5, 7, 150, 200, 250):
        d[f'sma{n}'] = d.c.rolling(n).mean()
    cs = pd.Series(corwin_schultz(d.h.values, d.l.values, d.c.values), index=d.index)
    d['spr'] = cs.rolling(21, min_periods=10).mean().shift(1).fillna(0)
    return d


B = {t: bars(t) for t in ['SPY', 'QQQ', 'IWM', 'DIA', 'EFA', 'AGG', 'SHY']}


def costs_for(spr_in, spr_out):
    return {'c05': (0.0005, 0.0005), 'c10': (0.001, 0.001), 'c05spr': (0.0005 + spr_in / 2, 0.0005 + spr_out / 2)}


# ---------------- trade strategies ----------------
def trade_rows(sym, d, i_in, px_in, i_out, px_out, contrib_fn):
    risk = 2.5 * d.atr.iloc[i_in if contrib_fn == 'close' else i_in - 1] / px_in
    row = dict(sym=sym, date=d.index[i_in].strftime('%Y-%m-%d'), exit_date=d.index[i_out].strftime('%Y-%m-%d'),
               entry=px_in, exit=px_out, risk=risk)
    for k, (ci, co) in costs_for(d.spr.iloc[i_in], d.spr.iloc[i_out]).items():
        ret = px_out * (1 - co) / (px_in * (1 + ci)) - 1
        row['ret_' + k] = ret; row['r_' + k] = ret / risk
    return row


def sim_rsi2(p):
    X, E, T = p['X'], p['E'], p['T']; out = []
    for s in ETF4:
        d = B[s]; o, c = d.o.values, d.c.values; smaT, smaE, rsi = d[f'sma{T}'].values, d[f'sma{E}'].values, d.rsi2.values
        n = len(d); i = 0
        while i < n - 1:
            if not np.isnan(smaT[i]) and c[i] > smaT[i] and rsi[i] < X:
                ein = i + 1; j = ein
                while j < n - 1 and not (c[j] > smaE[j] or j - ein + 1 >= 10):
                    j += 1
                if j >= n - 1:
                    break
                out.append(trade_rows(s, d, ein, o[ein], j + 1, o[j + 1], 'open')); i = j + 1
            else:
                i += 1
    return pd.DataFrame(out)


def sim_tom(p):
    a, b = p['a'], p['b']; out = []
    for s in ETF4:
        d = B[s]; c = d.c.values; idx = d.index
        last = np.where(idx.to_period('M')[1:] != idx.to_period('M')[:-1])[0]  # last day of each month (not the final month)
        for m in last:
            ei, xi = m - a, m + b
            if ei < 20 or xi >= len(d):
                continue
            out.append(trade_rows(s, d, ei, c[ei], xi, c[xi], 'close'))
    return pd.DataFrame(out)


CACHE = {}
def run_trades(name, fn, p, start, end):
    key = (name, tuple(sorted(p.items())))
    if key not in CACHE:
        CACHE[key] = fn(p)
    t = CACHE[key]
    return t[(t.date >= start) & (t.date <= end)].assign(r=lambda x: x.r_c05)


def pf(x):
    x = np.asarray(x); g, l = x[x > 0].sum(), -x[x < 0].sum()
    return round(float(g / l), 3) if l > 0 else None


def trade_equity(t, key='c05'):
    """Daily book returns, 25% sleeve per ETF, cash 0%. Uses fills and costs at the given level."""
    days = B['SPY'].loc[HOLD[0]:HOLD[1]].index; R = pd.Series(0.0, index=days)
    cl = {'c05': (0.0005, 0.0005), 'c10': (0.001, 0.001)}[key]
    for _, r in t.iterrows():
        d = B[r.sym]; seg = d.loc[r.date:r.exit_date]
        val = np.empty(len(seg));
        px_in = r.entry * (1 + cl[0]); prev = px_in
        for k in range(len(seg)):
            last = k == len(seg) - 1
            px = (r.exit * (1 - cl[1])) if last else seg.c.iloc[k]
            if k == 0 and len(seg) == 1:
                px = r.exit * (1 - cl[1])
            val[k] = px / prev - 1; prev = px
        R.loc[seg.index.intersection(days)] += 0.25 * pd.Series(val, index=seg.index).reindex(seg.index.intersection(days)).values
    return R


def regime_tags():
    s = B['SPY'].c; sma = s.rolling(200).mean(); rv = np.log(s).diff().rolling(20).std() * np.sqrt(252)
    g = pd.DataFrame({'above200': (s.shift(1) > sma.shift(1)), 'rv': rv.shift(1)})
    w = g.loc[HOLD[0]:HOLD[1], 'rv']; cuts = (w.quantile(1 / 3), w.quantile(2 / 3))
    g['vol'] = np.where(g.rv <= cuts[0], 'low', np.where(g.rv <= cuts[1], 'mid', 'high'))
    return g, [round(float(x), 4) for x in cuts]


REG, CUTS = regime_tags()


def regime_table(dates, vals):
    df = pd.DataFrame({'d': pd.to_datetime(dates), 'v': np.asarray(vals, float)})
    df['trend'] = np.where(REG.above200.reindex(df.d).values, 'SPY>200d', 'SPY<200d'); df['vol'] = REG.vol.reindex(df.d).values
    out = {}
    for col in ('trend', 'vol'):
        for k, g in df.groupby(col):
            out[f'{col}:{k}'] = clustered_ci(g.d.dt.strftime('%Y-%m-%d'), g.v)
    return out


def wf_trades(name, fn, grid):
    pts = [dict(zip(grid, v)) for v in __import__('itertools').product(*grid.values())]
    segs, pooled = [], []
    for y in range(2011, 2024):
        t0 = pd.Timestamp(f'{y}-01-01'); tr0 = t0 - pd.DateOffset(months=36)
        best, be = None, -np.inf
        for p in pts:
            tr = run_trades(name, fn, p, tr0.strftime('%Y-%m-%d'), (t0 - pd.Timedelta(days=1)).strftime('%Y-%m-%d'))
            if len(tr) >= 30 and tr.r.mean() > be:
                best, be = p, float(tr.r.mean())
        te = run_trades(name, fn, best, f'{y}-01-01', f'{y}-12-31') if best else pd.DataFrame(columns=['date', 'r'])
        pooled.append(te[['date', 'r']])
        segs.append(dict(year=y, params=best, trainExpR=round(be, 4), n=int(len(te)), expR=round(float(te.r.mean()), 4) if len(te) else None))
    P = pd.concat(pooled); st = clustered_ci(P.date, P.r); pos = sum((s['expR'] or 0) > 0 for s in segs)
    ch = {'pooled OOS expR>=0.10': (st['meanR'] or -1) >= 0.10, 'pooled OOS CI low>0': st['ci95'][0] > 0, f'segments positive {pos}/13 (>half)': pos > 6.5}
    return dict(segments=segs, pooled=st, checks=ch, PASS=all(ch.values()))


def neighbours_trades(name, fn, grid, center):
    c = run_trades(name, fn, center, *HOLD); ce = float(c.r.mean()); rows = []
    for k, vals in grid.items():
        i = vals.index(center[k])
        for j in (i - 1, i + 1):
            if 0 <= j < len(vals):
                p = dict(center); p[k] = vals[j]; t = run_trades(name, fn, p, *HOLD); e = float(t.r.mean())
                rows.append(dict(param=k, value=vals[j], n=int(len(t)), expR=round(e, 4), ok=bool(len(t) >= 50 and e > 0 and ce > 0 and e >= 0.5 * ce)))
    return dict(centerExpR=round(ce, 4), neighbors=rows, PASS=bool(ce > 0 and all(r['ok'] for r in rows)))


def score_trades(name, fn, grid, center):
    t = run_trades(name, fn, center, *HOLD)
    res = dict(n=int(len(t)), unproven=bool(len(t) < 150))
    for k in ('c05', 'c10', 'c05spr'):
        res[k] = dict(clustered_ci(t.date, t['r_' + k]), meanRet=round(float(t['ret_' + k].mean()), 5), profitFactor=pf(t['r_' + k]))
    yrs = t.groupby(t.date.str[:4]).r_c05.mean(); res['years'] = {k: round(float(v), 4) for k, v in yrs.items()}
    eq = {}
    for k in ('c05', 'c10'):
        R = trade_equity(t, k); eq[k] = dict(sharpe=round(sharpe(R), 3), maxDD=round(mdd(R.values), 4), cagr=round(float((1 + R).prod() ** (252 / len(R)) - 1), 4))
    spy = B['SPY'].c.loc[HOLD[0]:HOLD[1]].pct_change().fillna(0)
    res['equity_25pct_sleeves'] = eq; res['spyBH'] = dict(sharpe=round(sharpe(spy), 3), maxDD=round(mdd(spy.values), 4))
    res['avgHoldSessions'] = round(float(np.mean([len(B[r.sym].loc[r.date:r.exit_date]) - 1 for _, r in t.iterrows()])), 2)
    res['walkForward'] = wf_trades(name, fn, grid)
    res['neighbors'] = neighbours_trades(name, fn, grid, center)
    res['regime'] = regime_table(t.date, t.r_c05)
    pos = sum(v > 0 for v in yrs.values)
    ch = {'n>=150': len(t) >= 150, 'expR>=0.20 @0.05%': res['c05']['meanR'] >= 0.20, 'CI low>0': res['c05']['ci95'][0] > 0,
          'expR>0 @0.10%': res['c10']['meanR'] > 0, f'years positive {pos}/{len(yrs)} (>half)': pos > len(yrs) / 2,
          'walk-forward': res['walkForward']['PASS'], 'neighbors stable': res['neighbors']['PASS']}
    res['checks'] = ch; res['PASS'] = all(ch.values()); res['top5_share_of_sumR'] = round(float(t.r_c05.nlargest(5).sum() / t.r_c05.sum()), 3) if t.r_c05.sum() > 0 else None
    return res, t


# ---------------- S1 GEM ----------------
GEMDAYS = B['SPY'].index[B['SPY'].index >= '2005-01-03']
def gem_signals(L):
    C = pd.DataFrame({t: B[t].c for t in ['SPY', 'EFA', 'SHY', 'AGG']}).reindex(B['SPY'].index)
    ret = C / C.shift(21 * L) - 1; idx = C.index
    me = idx[np.r_[idx.to_period('M')[1:] != idx.to_period('M')[:-1], False]]
    sig = {}
    for m in me:
        r = ret.loc[m]
        if r.isna().any():
            continue
        sig[m] = ('SPY' if r.SPY >= r.EFA else 'EFA') if r.SPY > r.SHY else 'AGG'
    return pd.Series(sig)


def gem_sim(L, start, end, c, fresh=True):
    sig = gem_signals(L); days = B['SPY'].loc[start:end].index
    O = pd.DataFrame({t: B[t].o for t in ['SPY', 'EFA', 'AGG']}).reindex(B['SPY'].index)
    C = pd.DataFrame({t: B[t].c for t in ['SPY', 'EFA', 'AGG']}).reindex(B['SPY'].index)
    allidx = B['SPY'].index; R = []; hold = sig[sig.index < days[0]].iloc[-1]; switches = 0; held = []
    for n, t in enumerate(days):
        pi = allidx.get_loc(t) - 1; prev_t = allidx[pi]
        target = sig[sig.index <= prev_t].iloc[-1]
        if n == 0:
            hold = target; r = C.at[t, hold] / (O.at[t, hold] * (1 + c)) - 1
        elif target != hold:
            r = O.at[t, hold] / C.at[prev_t, hold] * (1 - c) / (1 + c) * C.at[t, target] / O.at[t, target] - 1; hold = target; switches += 1
        else:
            r = C.at[t, hold] / C.at[prev_t, hold] - 1
        R.append(r); held.append(hold)
    spyc = C.SPY
    S = [spyc.at[days[0]] / (O.at[days[0], 'SPY'] * (1 + c)) - 1] + list((spyc.loc[days] / spyc.shift(1).loc[days] - 1).values[1:])
    return pd.DataFrame({'strategy': R, 'spy': S, 'hold': held}, index=days), switches


def block_ci_mean(r, block=21, reps=10000, seed=20261214):
    r = np.asarray(r); n = len(r); rng = np.random.default_rng(seed); k = int(np.ceil(n / block))
    m = [r[(rng.integers(0, n, size=k)[:, None] + np.arange(block)[None, :]).ravel()[:n] % n].mean() for _ in range(reps)]
    return [round(float(np.percentile(m, 2.5)), 6), round(float(np.percentile(m, 97.5)), 6)]


def score_gem():
    res = {}
    D, sw = gem_sim(12, *HOLD, 0.0005)
    E = (1 + D[['strategy', 'spy']]).cumprod()
    ev = evaluate(E / (1 + D[['strategy', 'spy']].iloc[0]) * (1 + D[['strategy', 'spy']].iloc[0]))
    res['c05'] = ev; res['switches'] = sw
    mon = (1 + D.strategy).groupby(D.index.to_period('M')).prod() - 1
    res['holdingMonths'] = int(len(mon)); res['meanMonthly'] = round(float(mon.mean()), 5); res['profitFactorMonthly'] = pf(mon)
    res['meanDaily'] = round(float(D.strategy.mean()), 6); res['meanDailyBlockCI95'] = block_ci_mean(D.strategy.values)
    res['monthsHeld'] = D.hold.groupby(D.index.to_period('M')).first().value_counts().to_dict()
    D10, _ = gem_sim(12, *HOLD, 0.001)
    res['c10'] = dict(sharpe=round(sharpe(D10.strategy), 3), maxDD=round(mdd(D10.strategy.values), 4), sharpeSPY=round(sharpe(D10.spy), 3), maxDDSPY=round(mdd(D10.spy.values), 4))
    yrs = (1 + D.strategy).groupby(D.index.year).prod() - 1; res['years'] = {int(k): round(float(v), 4) for k, v in yrs.items()}
    res['yearsSPY'] = {int(k): round(float(v), 4) for k, v in ((1 + D.spy).groupby(D.index.year).prod() - 1).items()}
    # walk-forward on continuous series (refit uses past only)
    cont = {L: gem_sim(L, '2005-01-03', HOLD[1], 0.0005)[0] for L in (6, 9, 12, 15)}
    segs, pooled = [], []
    for y in range(2011, 2024):
        t0 = pd.Timestamp(f'{y}-01-01'); tr0 = t0 - pd.DateOffset(months=36)
        sc = {L: sharpe(cont[L].strategy.loc[tr0:t0 - pd.Timedelta(days=1)]) for L in cont}
        Lb = max(sc, key=sc.get); seg = cont[Lb].loc[f'{y}-01-01':f'{y}-12-31']
        pooled.append(seg); segs.append(dict(year=y, L=Lb, ret=round(float((1 + seg.strategy).prod() - 1), 4), spyRet=round(float((1 + seg.spy).prod() - 1), 4)))
    P = pd.concat(pooled); pos = sum(s['ret'] > 0 for s in segs)
    wch = {'pooled OOS Sharpe > SPY': sharpe(P.strategy) > sharpe(P.spy), f'segments positive {pos}/13 (>half)': pos > 6.5}
    res['walkForward'] = dict(segments=segs, pooledSharpe=round(sharpe(P.strategy), 3), pooledSharpeSPY=round(sharpe(P.spy), 3), pooledMDD=round(mdd(P.strategy.values), 4), checks=wch, PASS=all(wch.values()))
    nb = []
    for L in (9, 15):
        Dn, _ = gem_sim(L, *HOLD, 0.0005)
        nb.append(dict(L=L, sharpe=round(sharpe(Dn.strategy), 3), maxDD=round(mdd(Dn.strategy.values), 4), ok=bool(sharpe(Dn.strategy) > sharpe(Dn.spy) and mdd(Dn.strategy.values) < mdd(Dn.spy.values))))
    res['neighbors'] = dict(rows=nb, PASS=all(r['ok'] for r in nb))
    res['regime'] = regime_table(D.index.strftime('%Y-%m-%d'), D.strategy.values)
    res['regimeSPY'] = regime_table(D.index.strftime('%Y-%m-%d'), D.spy.values)
    ch = {'>=150 holding months': res['holdingMonths'] >= 150, 'block: dSharpe p5>0 and dMDD p5>0': ev['PASS'],
          'mean daily block CI low>0': res['meanDailyBlockCI95'][0] > 0,
          '@0.10%: Sharpe>SPY and MDD<SPY': res['c10']['sharpe'] > res['c10']['sharpeSPY'] and res['c10']['maxDD'] < res['c10']['maxDDSPY'],
          f'years positive {sum(v > 0 for v in yrs.values)}/13': sum(v > 0 for v in yrs.values) > 6.5,
          'walk-forward': res['walkForward']['PASS'], 'neighbors': res['neighbors']['PASS']}
    res['checks'] = ch; res['PASS'] = all(ch.values())
    return res


if __name__ == '__main__':
    out = dict(preregSha256=hashlib.sha256((HERE / 'PREREGISTRATION-survey-2026-12-11.md').read_bytes()).hexdigest(),
               holdout=HOLD, volTercileCuts=CUTS, dataEnd=str(RAW.index.max().date()))
    out['S1_GEM'] = score_gem()
    s2, t2 = score_trades('rsi2', sim_rsi2, {'X': [5, 10, 15], 'E': [3, 5, 7], 'T': [150, 200, 250]}, {'X': 10, 'E': 5, 'T': 200})
    s3, t3 = score_trades('tom', sim_tom, {'a': [0, 1, 2], 'b': [2, 3, 4]}, {'a': 1, 'b': 3})
    out['S2_RSI2'] = s2; out['S3_TOM'] = s3
    t2.to_csv(HERE / 'trades_S2_rsi2_holdout.csv', index=False); t3.to_csv(HERE / 'trades_S3_tom_holdout.csv', index=False)
    json.dump(out, open(HERE / 'results_survey_holdout.json', 'w'), indent=1, default=str)
    print(json.dumps({k: (v['checks'], v['PASS']) for k, v in out.items() if isinstance(v, dict) and 'checks' in v}, indent=1, default=str))
