#!/usr/bin/env python3
"""Learning-to-Rank cross-sectional momentum (Poh, Lim, Zohren & Roberts, arXiv 2012.07149).
Dev-only gates: coverage, MDE, cost check. Loads no price dated after 2015-12-31.
Stages: --features (build dev feature panel), --gates (coverage + MDE, no returns), --cost (cost check).
Box-only data under /workspace/survfree-data/ is read locally and never written out.
"""
import json, os, sys, time
import numpy as np, pandas as pd

DATA = '/workspace/survfree-data/'
OUT = '/workspace/ltr-1226/'
DEV_END = pd.Timestamp('2015-12-31')
SEED = 20261226
PAIRS = [(8, 24), (16, 48), (32, 96)]
LAGS = [0, 21, 63, 126, 252]
FEATS = (['r63', 'r126', 'r252', 'n63', 'n126', 'n252', 'macd_sig'] +
         ['macd_%d_%d_l%d' % (s, l, k) for (s, l) in PAIRS for k in LAGS])
assert len(FEATS) == 22


def status(msg):
    with open(OUT + 'STATUS.md', 'a') as f:
        f.write('- %s ET: %s\n' % (time.strftime('%H:%M'), msg))


def load_prices():
    p = pd.read_parquet(DATA + 'prices.parquet', columns=['date', 'ticker', 'adj_close', 'close'])
    p['date'] = pd.to_datetime(p.date)
    p = p[p.date <= DEV_END].copy()
    assert p.date.max() <= DEV_END, 'dev guard'
    p['px'] = p.adj_close.fillna(p.close)
    p = p.dropna(subset=['px'])
    p = p[p.px > 0]
    return p


def build_features():
    p = load_prices()
    cal = pd.DatetimeIndex(np.sort(p.date.unique()))
    # keep tickers that were ever S&P 500 members 1993-2015 (features need history before 1996)
    m = pd.read_parquet(DATA + 'members.parquet')
    m['date'] = pd.to_datetime(m.date)
    ever = set(m[(m.date >= '1993-01-01') & (m.date <= DEV_END)].ticker.unique())
    p = p[p.ticker.isin(ever)]
    P = p.pivot_table(index='date', columns='ticker', values='px', aggfunc='last').reindex(cal)
    obs = P.notna()
    # internal gaps: forward fill only inside a ticker's own observed span (no outside patching)
    P = P.ffill()
    P = P.where(obs.cummax() & obs[::-1].cummax()[::-1])
    ret = P.pct_change(fill_method=None)
    sig_d = ret.ewm(span=63, min_periods=42).std()
    F = {}
    for k in (63, 126, 252):
        F['r%d' % k] = P / P.shift(k) - 1
        F['n%d' % k] = F['r%d' % k] / (sig_d * np.sqrt(k))
    ys = []
    for (s, l) in PAIRS:
        macd = P.ewm(alpha=1.0 / s, adjust=False, min_periods=3 * l).mean() - \
               P.ewm(alpha=1.0 / l, adjust=False, min_periods=3 * l).mean()
        xi = macd / P.rolling(63, min_periods=42).std()
        y = xi / xi.rolling(252, min_periods=189).std()
        ys.append(y)
        for k in LAGS:
            F['macd_%d_%d_l%d' % (s, l, k)] = y.shift(k)
    F['macd_sig'] = sum(y * np.exp(-y ** 2 / 4) / 0.89 for y in ys)
    # month ends
    cs = pd.Series(cal, index=cal)
    me = cs.groupby(cal.to_period('M')).max()
    me = me[(me.index >= pd.Period('1995-01', 'M'))]
    rows = []
    for name in FEATS:
        v = F[name].loc[me.values]
        v.index = me.index
        rows.append(v.stack(future_stack=True).rename(name))
    X = pd.concat(rows, axis=1)
    X.index.names = ['month', 'ticker']
    X = X.reset_index()
    X['month'] = X.month.astype(str)
    # ex-ante daily vol (span 63) at month end, for inverse-vol weights
    v = sig_d.loc[me.values]; v.index = me.index
    v = v.stack(future_stack=True).rename('sig_d').reset_index()
    v.columns = ['month', 'ticker', 'sig_d']; v['month'] = v.month.astype(str)
    X = X.merge(v, on=['month', 'ticker'], how='left')
    # prices at month end and last price within month (delisting exits)
    pm = P.loc[me.values].copy(); pm.index = me.index
    pm = pm.stack(future_stack=True).rename('pme').reset_index(); pm.columns = ['month', 'ticker', 'pme']
    pm['month'] = pm.month.astype(str)
    X = X.merge(pm, on=['month', 'ticker'], how='left')
    # 21-trading-day forward return from each month end (label)
    pos = {d: i for i, d in enumerate(cal)}
    lab = []
    for per, d in me.items():
        i = pos[d]
        if i + 21 < len(cal):
            r21 = P.iloc[i + 21] / P.iloc[i] - 1
            end = cal[i + 21]
        else:
            r21 = pd.Series(np.nan, index=P.columns); end = pd.NaT
        lab.append(pd.DataFrame({'month': str(per), 'ticker': r21.index, 'r21': r21.values, 'lab_end': end}))
    X = X.merge(pd.concat(lab), on=['month', 'ticker'], how='left')
    X.to_parquet(OUT + 'features_dev.parquet', index=False)
    med = pd.DataFrame({'month': me.index.astype(str), 'date': me.values})
    med.to_csv(OUT + 'month_ends_dev.csv', index=False)
    # last observed price within each month, for names that stop trading mid-month
    q = p.copy(); q['month'] = q.date.dt.to_period('M').astype(str)
    lastp = q.sort_values('date').groupby(['month', 'ticker']).px.last().reset_index().rename(columns={'px': 'plast'})
    lastp.to_parquet(OUT + 'lastp_dev.parquet', index=False)
    print('features', X.shape, 'complete', int(X[FEATS].notna().all(axis=1).sum()))



def members_lookup():
    m = pd.read_parquet(DATA + 'members.parquet')
    m['date'] = pd.to_datetime(m.date)
    snaps = np.sort(m.date.unique())
    snap = {d: set(g.ticker) for d, g in m.groupby('date')}
    def at(d):
        i = np.searchsorted(snaps, np.datetime64(d), side='right') - 1
        return snap[snaps[i]]
    return at


def load_spy():
    s = json.load(open(OUT + 'spy_raw.json'))['chart']['result'][0]
    ser = pd.Series(s['indicators']['adjclose'][0]['adjclose'],
                    index=pd.to_datetime(s['timestamp'], unit='s').normalize())
    ser = ser[ser.index <= DEV_END].dropna()
    assert ser.index.max() <= DEV_END
    return ser


def decile_labels(r):
    """graded relevance 0..9 = decile of the 21-day forward return within the month's cross-section"""
    rk = pd.Series(r).rank(method='first', pct=True).values
    return np.minimum((rk * 10).astype(int), 9)


def gates():
    """Coverage and MDE from counts only. Reads no returns."""
    C = pd.read_csv(OUT + 'coverage_dev.csv')
    out = {'coverage_by_year_feature_pct': {str(y): round(100 * g.feat.sum() / g.nm.sum(), 2) for y, g in C.groupby('yr')},
           'coverage_by_year_price_pct': {str(y): round(100 * g.px.sum() / g.nm.sum(), 2) for y, g in C.groupby('yr')}}
    for a, b in [(1996, 2015), (2005, 2015)]:
        s = C[(C.yr >= a) & (C.yr <= b)]
        out['coverage_%d_%d' % (a, b)] = dict(price_pct=round(100 * s.px.sum() / s.nm.sum(), 3),
                                              feature_pct=round(100 * s.feat.sum() / s.nm.sum(), 3))
    z = 1.959964 + 0.8416212
    opts = {'1996_2015_window_oos_2001-02_2015-12': ('2001-02', '2015-12'),
            '2005_2015_window_oos_if_trained_from_1996': ('2005-01', '2015-12'),
            '2005_2015_only_burnin_inside_window': ('2010-02', '2015-12')}
    out['mde'] = {}
    for k, (a, b) in opts.items():
        n = len(pd.period_range(a, b, freq='M'))
        out['mde'][k] = dict(oos_months=n, years=round(n / 12, 3), mde_ir_annualized=round(z / np.sqrt(n / 12), 4))
    json.dump(out, open(OUT + 'gates.json', 'w'), indent=1)
    print(json.dumps(out, indent=1))


def run_models():
    """Walk-forward LightGBM lambdarank, default hyperparameters, expanding window, retrain every 5 years."""
    import lightgbm as lgb
    X = pd.read_parquet(OUT + 'features_dev.parquet')
    at = members_lookup()
    me = pd.read_csv(OUT + 'month_ends_dev.csv'); me['date'] = pd.to_datetime(me.date)
    med = dict(zip(me.month, me.date))
    X['is_member'] = [t in at(med[mo]) for mo, t in zip(X.month, X.ticker)]
    X['complete'] = X[FEATS].notna().all(axis=1)
    X['mp'] = pd.PeriodIndex(X.month, freq='M')
    pool = X[X.is_member & X.complete & X.r21.notna()].copy()
    pool['lab'] = pool.groupby('month').r21.transform(lambda r: pd.Series(decile_labels(r.values), index=r.index))
    retrains = [pd.Period('2000-12', 'M'), pd.Period('2005-12', 'M'), pd.Period('2010-12', 'M')]
    scores = []
    info = []
    for j, R in enumerate(retrains):
        Rd = med[str(R)]
        tr = pool[(pool.mp >= pd.Period('1996-01', 'M')) & (pool.lab_end <= Rd)].sort_values(['mp', 'ticker'])
        grp = tr.groupby('mp', sort=True).size().values
        ds = lgb.Dataset(tr[FEATS].values, label=tr.lab.values.astype(int), group=grp)
        params = dict(objective='lambdarank', seed=SEED, deterministic=True, num_threads=3, verbosity=-1)
        booster = lgb.train(params, ds, num_boost_round=100)
        lo = R + 1
        hi = retrains[j + 1] if j + 1 < len(retrains) else pd.Period('2015-11', 'M')
        pr = X[X.is_member & X.complete & (X.mp >= lo) & (X.mp <= hi)].copy()
        pr['score'] = booster.predict(pr[FEATS].values)
        scores.append(pr[['month', 'ticker', 'score']])
        info.append(dict(retrain_at=str(R), train_months=int(len(grp)), train_rows=int(len(tr)),
                         first_train=str(tr.mp.min()), last_train=str(tr.mp.max()),
                         predict_formations='%s..%s' % (lo, hi)))
        booster.save_model(OUT + 'model_%s.txt' % R)
    S = pd.concat(scores)
    S.to_parquet(OUT + 'scores_dev.parquet', index=False)
    json.dump(info, open(OUT + 'models_info.json', 'w'), indent=1)
    print(json.dumps(info, indent=1))



NDRAW = 2000


def costcheck():
    """Dev cost check on OOS holding months 2001-02..2015-12 (chosen window 1996-2015)."""
    X = pd.read_parquet(OUT + 'features_dev.parquet')
    S = pd.read_parquet(OUT + 'scores_dev.parquet')
    at = members_lookup()
    spy = load_spy()
    me = pd.read_csv(OUT + 'month_ends_dev.csv'); me['date'] = pd.to_datetime(me.date)
    months = list(me.month); med = dict(zip(me.month, me.date))
    lastp = pd.read_parquet(OUT + 'lastp_dev.parquet')
    lastp = {(a, b): c for a, b, c in zip(lastp.month, lastp.ticker, lastp.plast)}
    pme = {(a, b): c for a, b, c in zip(X.month, X.ticker, X.pme)}
    sig = {(a, b): c for a, b, c in zip(X.month, X.ticker, X.sig_d)}
    score = {(a, b): c for a, b, c in zip(S.month, S.ticker, S.score)}
    complete = {(a, b) for a, b, c in zip(X.month, X.ticker, X[FEATS].notna().all(axis=1)) if c}

    def fwd(i, tk):
        t, n = months[i], months[i + 1]
        p0 = pme.get((t, tk), np.nan)
        if pd.isna(p0) or p0 <= 0:
            return np.nan, 'noentry'
        p1 = pme.get((n, tk), np.nan)
        if pd.notna(p1):
            return p1 / p0 - 1, 'ok'
        pl = lastp.get((n, tk), np.nan)
        if pd.notna(pl):
            return pl / p0 - 1, 'delist_last'
        return np.nan, 'noprice'

    def wavg(rets, vols):
        rets = np.asarray(rets, float); vols = np.asarray(vols, float)
        ok = np.isfinite(rets)
        rets, vols = rets[ok], vols[ok]
        if len(rets) == 0:
            return np.nan
        w = np.where(np.isfinite(vols) & (vols > 0), 1.0 / np.where(vols > 0, vols, 1), np.nan)
        if not np.isfinite(w).all():
            w = np.where(np.isfinite(w), w, np.nanmedian(w) if np.isfinite(w).any() else 1.0)
        return float((w * rets).sum() / w.sum())

    rng = np.random.default_rng(SEED)
    res, held_rows = [], []
    for i, t in enumerate(months):
        if not (pd.Period('2001-01', 'M') <= pd.Period(t, 'M') <= pd.Period('2015-11', 'M')):
            continue
        mem = sorted(at(med[t]))
        nmem = len(mem)
        elig = [tk for tk in mem if (t, tk) in complete and (t, tk) in score]
        fr, st = {}, {}
        for tk in mem:
            fr[tk], st[tk] = fwd(i, tk)
        avail = [tk for tk in elig if pd.notna(fr[tk])]
        N = len(elig)
        k = N - int(np.floor(0.9 * N))
        # LTR top decile
        top = sorted(elig, key=lambda tk: (-score[(t, tk)], tk))[:k]
        # 12-1 reference: P(t-1)/P(t-12) - 1
        t1, t12 = months[i - 1], months[i - 12]
        mom = {}
        for tk in elig:
            a, b = pme.get((t12, tk), np.nan), pme.get((t1, tk), np.nan)
            if pd.notna(a) and pd.notna(b) and a > 0:
                mom[tk] = b / a - 1
        km = len(mom) - int(np.floor(0.9 * len(mom)))
        topm = sorted(mom, key=lambda tk: (-mom[tk], tk))[:km]

        def port(names):
            rr = [fr[tk] for tk in names if pd.notna(fr[tk])]
            vv = [sig.get((t, tk), np.nan) for tk in names if pd.notna(fr[tk])]
            return wavg(rr, vv), rr
        p_ltr, rr = port(top)
        p_mom, rrm = port(topm)
        # random control: k random eligible members with a forward return, inverse-vol weighted
        arr = np.array(avail)
        draws = []
        for _ in range(NDRAW):
            pick = rng.choice(arr, size=k, replace=False)
            draws.append(wavg([fr[tk] for tk in pick], [sig.get((t, tk), np.nan) for tk in pick]))
        rnd = float(np.mean(draws))
        ew = float(np.mean([fr[tk] for tk in avail]))
        d0, d1 = med[t], med[months[i + 1]]
        spyr = spy[spy.index <= d1].iloc[-1] / spy[spy.index <= d0].iloc[-1] - 1
        # loser bound: members without complete features (or no entry price) charged -100%
        missing = [tk for tk in mem if tk not in elig]
        held_missing = [tk for tk in top if pd.isna(fr[tk])]
        lb = (sum(rr) + (-1.0) * (len(missing) + len(held_missing))) / (len(rr) + len(missing) + len(held_missing))
        for tk in top:
            held_rows.append((months[i + 1], tk, fr[tk]))
        res.append(dict(formation=t, hold=months[i + 1], nmem=nmem, nelig=N, k=k, ltr=p_ltr, mom=p_mom,
                        rnd=rnd, ew=ew, spy=spyr, ltr_stock_mean=float(np.mean(rr)),
                        mom_stock_mean=float(np.mean(rrm)), lb_ltr=lb, nmissing=len(missing),
                        delist_exits=sum(1 for tk in top if st[tk] == 'delist_last')))
    R = pd.DataFrame(res)
    R.to_csv(OUT + 'dev_costcheck_months.csv', index=False)
    pd.DataFrame(held_rows, columns=['hold', 'ticker', 'ret']).to_csv(OUT + 'dev_held.csv', index=False)

    def lb95(x):
        x = np.asarray(x); return x.mean() - 1.959964 * x.std(ddof=1) / np.sqrt(len(x))

    def block(col):
        ex_s, ex_r = R[col] - R.spy, R[col] - R.rnd
        return dict(gross_pct=round(100 * R[col].mean(), 4),
                    excess_vs_spy_pct=round(100 * ex_s.mean(), 4),
                    lb95_excess_spy_pct=round(100 * lb95(ex_s), 4),
                    excess_vs_random_pct=round(100 * ex_r.mean(), 4),
                    lb95_excess_random_pct=round(100 * lb95(ex_r), 4),
                    excess_vs_ew_pct=round(100 * (R[col] - R.ew).mean(), 4),
                    sd_excess_spy_pct=round(100 * ex_s.std(ddof=1), 4),
                    t_excess_spy=round(ex_s.mean() / (ex_s.std(ddof=1) / np.sqrt(len(R))), 3))
    n = len(R); z = 1.959964 + 0.8416212
    out = dict(n_months=n, first_hold=R.hold.iloc[0], last_hold=R.hold.iloc[-1],
               spy_pct=round(100 * R.spy.mean(), 4), random_pct=round(100 * R.rnd.mean(), 4),
               ew_pct=round(100 * R.ew.mean(), 4),
               ltr=block('ltr'), mom_12_1=block('mom'),
               ltr_stock_month_gross_pct=round(100 * R.ltr_stock_mean.mean(), 4),
               mom_stock_month_gross_pct=round(100 * R.mom_stock_mean.mean(), 4),
               loser_bound_gross_pct=round(100 * R.lb_ltr.mean(), 4),
               loser_bound_excess_spy_pct=round(100 * (R.lb_ltr - R.spy).mean(), 4),
               loser_bound_excess_random_pct=round(100 * (R.lb_ltr - R.rnd).mean(), 4),
               median_k=float(R.k.median()), stock_months=int(R.k.sum()),
               delist_exits=int(R.delist_exits.sum()),
               mde_ir_annualized=round(z / np.sqrt(n / 12), 4),
               mde_excess_vs_spy_pct_per_month=round(100 * z * (R.ltr - R.spy).std(ddof=1) / np.sqrt(n), 4),
               mde_excess_vs_random_pct_per_month=round(100 * z * (R.ltr - R.rnd).std(ddof=1) / np.sqrt(n), 4))
    ex = R[~R.hold.str[:4].isin(['2008', '2009'])]
    out['ex_2008_09_info_only'] = dict(n=len(ex), ltr_gross_pct=round(100 * ex.ltr.mean(), 4),
                                       excess_vs_spy_pct=round(100 * (ex.ltr - ex.spy).mean(), 4),
                                       excess_vs_random_pct=round(100 * (ex.ltr - ex.rnd).mean(), 4))
    sub = R[R.hold.str[:4].astype(int) >= 2005]
    out['sub_2005_2015_info_only'] = dict(n=len(sub), ltr_gross_pct=round(100 * sub.ltr.mean(), 4),
                                          excess_vs_spy_pct=round(100 * (sub.ltr - sub.spy).mean(), 4),
                                          excess_vs_random_pct=round(100 * (sub.ltr - sub.rnd).mean(), 4))
    R['yr'] = R.hold.str[:4]
    out['by_year'] = {y: dict(ltr=round(100 * g.ltr.mean(), 3), mom=round(100 * g.mom.mean(), 3),
                              spy=round(100 * g.spy.mean(), 3), rnd=round(100 * g.rnd.mean(), 3),
                              ex_spy=round(100 * (g.ltr - g.spy).mean(), 3),
                              ex_rnd=round(100 * (g.ltr - g.rnd).mean(), 3))
                      for y, g in R.groupby('yr')}
    json.dump(out, open(OUT + 'costcheck.json', 'w'), indent=1)
    print(json.dumps(out, indent=1))



def metrics():
    """Swing-style metrics for the LTR long-only top decile on dev OOS months. Costs charged as a full
    round trip (both sides) every month, an upper bound that ignores names carried over between months."""
    R = pd.read_csv(OUT + 'dev_costcheck_months.csv')
    spy = load_spy()
    me = pd.read_csv(OUT + 'month_ends_dev.csv'); me['date'] = pd.to_datetime(me.date)
    med = dict(zip(me.month, me.date))
    months = list(me.month)
    d0 = med[months[months.index(R.formation.iloc[0])]]
    d1 = med[R.hold.iloc[-1]]
    bh = spy[spy.index <= d1].iloc[-1] / spy[spy.index <= d0].iloc[-1] - 1
    yrs = len(R) / 12
    out = {'period': '%s..%s' % (R.hold.iloc[0], R.hold.iloc[-1]), 'years': round(yrs, 3),
           'spy_buy_hold_total_pct': round(100 * bh, 2),
           'spy_buy_hold_cagr_pct': round(100 * ((1 + bh) ** (1 / yrs) - 1), 2)}
    for name, col in [('ltr', 'ltr'), ('mom_12_1', 'mom')]:
        out[name] = {}
        for cost in [0.0, 0.0005, 0.0010, 0.0015]:
            r = (1 + R[col]) * (1 - cost) ** 2 - 1
            eq = (1 + r).cumprod().values
            eqv = np.r_[1.0, eq]
            dd = eqv / np.maximum.accumulate(eqv) - 1
            wins, losses = r[r > 0], r[r < 0]
            streak, worst, sstart = 0, (0, 0.0, None, None), 0
            for i in range(len(r)):
                if r.iloc[i] < 0:
                    if streak == 0:
                        sstart = i
                    streak += 1
                    p2t = eqv[i + 1] / eqv[sstart] - 1
                    if streak > worst[0] or (streak == worst[0] and p2t < worst[1]):
                        worst = (streak, p2t, R.hold.iloc[sstart], R.hold.iloc[i])
                else:
                    streak = 0
            # deepest drawdown span
            out[name]['cost_%g_per_side' % cost] = dict(
                total_return_pct=round(100 * (eq[-1] - 1), 2),
                cagr_pct=round(100 * (eq[-1] ** (1 / yrs) - 1), 2),
                max_dd_pct=round(100 * dd.min(), 2),
                win_rate_pct=round(100 * (r > 0).mean(), 2),
                avg_win_pct=round(100 * wins.mean(), 3),
                avg_loss_pct=round(100 * losses.mean(), 3),
                profit_factor=round(wins.sum() / -losses.sum(), 3),
                months=len(r), trade_count_stock_months=int(R.k.sum()), avg_hold_months=1,
                worst_losing_streak_months=worst[0],
                worst_streak_peak_to_trough_pct=round(100 * worst[1], 2),
                worst_streak_span='%s..%s' % (worst[2], worst[3]))
    ew = (1 + R.ew).prod() - 1
    out['ew_members_compounded_total_pct'] = round(100 * ew, 2)
    out['ew_members_cagr_pct'] = round(100 * ((1 + ew) ** (1 / yrs) - 1), 2)
    json.dump(out, open(OUT + 'metrics.json', 'w'), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    if '--features' in sys.argv:
        build_features()
    if '--gates' in sys.argv:
        gates()
    if '--models' in sys.argv:
        run_models()
    if '--cost' in sys.argv:
        costcheck()
    if '--metrics' in sys.argv:
        metrics()
