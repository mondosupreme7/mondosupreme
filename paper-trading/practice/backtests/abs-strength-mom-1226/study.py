#!/usr/bin/env python3
"""Absolute Strength Momentum (Gulen & Petkova): dev-only cost and power check, 2005-2015.
Loads no price after 2015-12-31. Primary arm: long-only equal-weight winners, cash if < 5 winners.
"""
import json, sys
import numpy as np, pandas as pd

DATA = '/workspace/survfree-data/'
OUT = '/workspace/asm-1226/'
DEV_END = pd.Timestamp('2015-12-31')
SEED = 20261226
NDRAW = 2000

def load():
    p = pd.read_parquet(DATA + 'prices.parquet', columns=['date', 'ticker', 'adj_close', 'close'])
    p['date'] = pd.to_datetime(p.date)
    p = p[p.date <= DEV_END].copy()
    assert p.date.max() <= DEV_END
    p['px'] = p.adj_close.fillna(p.close)
    m = pd.read_parquet(DATA + 'members.parquet')
    m['date'] = pd.to_datetime(m.date)
    spy = json.load(open(OUT + 'spy_raw.json'))['chart']['result'][0]
    s = pd.Series(spy['indicators']['adjclose'][0]['adjclose'],
                  index=pd.to_datetime(spy['timestamp'], unit='s').normalize())
    s = s[s.index <= DEV_END].dropna()
    return p, m, s

def main():
    p, m, spy = load()
    cal = pd.Series(np.sort(p.date.unique()))
    me = cal.groupby(cal.dt.to_period('M')).max()
    me = me[me.index >= pd.Period('1998-12', 'M')]
    months = list(me.index)
    med = me.values  # month-end dates

    # month-end price panel: price on the month-end trading day (exact date)
    pm = p[p.date.isin(med)].pivot_table(index='date', columns='ticker', values='px')
    pm = pm.reindex(pd.DatetimeIndex(med))
    pm.index = months
    # last available price within each month, for exits of names that stop trading mid-month
    p['ym'] = p.date.dt.to_period('M')
    lastp = p.sort_values('date').groupby(['ticker', 'ym']).px.last().unstack(0)

    snap_dates = np.sort(m.date.unique())
    snap = {d: set(g.ticker) for d, g in m.groupby('date')}
    def members_at(d):
        i = np.searchsorted(snap_dates, np.datetime64(d), side='right') - 1
        return snap[snap_dates[i]]

    # signals: at formation month-end t, ret11 = P(t-1)/P(t-12) - 1
    rows = []
    for i, t in enumerate(months):
        if i < 12:
            continue
        mem = members_at(med[i])
        a = pm.loc[months[i - 12]]
        b = pm.loc[months[i - 1]]
        for tk in mem:
            va = a.get(tk, np.nan); vb = b.get(tk, np.nan)
            sig = vb / va - 1 if (pd.notna(va) and pd.notna(vb) and va > 0) else np.nan
            rows.append((t, tk, sig))
    S = pd.DataFrame(rows, columns=['t', 'ticker', 'sig'])

    def fwd(t_idx, tk):
        """holding return from close of month t to close of month t+1; if no t+1 price, last price in month t+1."""
        t = months[t_idx]; n = months[t_idx + 1]
        p0 = pm.loc[t].get(tk, np.nan)
        if pd.isna(p0) or p0 <= 0:
            return np.nan, 'noentry'
        p1 = pm.loc[n].get(tk, np.nan)
        if pd.notna(p1):
            return p1 / p0 - 1, 'ok'
        if tk in lastp.columns and n in lastp.index and pd.notna(lastp.loc[n, tk]):
            return lastp.loc[n, tk] / p0 - 1, 'delist_last'
        return np.nan, 'noprice'

    # formation months: holding month (t+1) within 2005-01..2015-12
    form = [t for t in months if pd.Period('2004-12', 'M') <= t <= pd.Period('2015-11', 'M')]
    hist_start = pd.Period('2000-01', 'M')
    rng = np.random.default_rng(SEED)
    res = []
    cover = []
    for t in form:
        i = months.index(t)
        cur = S[S.t == t]
        nmem = len(cur)
        nsig = int(cur.sig.notna().sum())
        cover.append((t, nmem, nsig))
        hist = S[(S.t >= hist_start) & (S.t < t)].sig.dropna().values
        p90 = np.percentile(hist, 90); p10 = np.percentile(hist, 10)
        wthr = max(p90, 0.0); lthr = min(p10, 0.0)
        win = cur[cur.sig >= wthr].ticker.tolist()
        los = cur[cur.sig <= lthr].ticker.tolist()
        # forward returns for all members
        fr = {}
        status = {}
        for tk in cur.ticker:
            fr[tk], status[tk] = fwd(i, tk)
        avail = [tk for tk in cur.ticker if pd.notna(fr[tk])]
        ew = np.mean([fr[tk] for tk in avail]) if avail else np.nan
        spyr = spy_month(spy, med[i], med[i + 1])
        nw = len(win)
        invested = nw >= 5
        held = win if invested else []
        wret = [fr[tk] for tk in held if pd.notna(fr[tk])]
        port = np.mean(wret) if held else 0.0
        # random control: same count of random members with a forward return
        k = len(held)
        if k > 0 and len(avail) >= k:
            arr = np.array([fr[tk] for tk in avail])
            draws = np.array([rng.choice(arr, size=k, replace=False).mean() for _ in range(NDRAW)])
            rnd = draws.mean()
        else:
            rnd = 0.0
        # losers leg
        lret = [fr[tk] for tk in los if pd.notna(fr[tk])]
        lport = np.mean(lret) if lret else 0.0
        # loser bound: missing-signal members assumed held with -100%; held winners missing fwd -> -100%
        nmiss = nmem - nsig
        miss_held = sum(1 for tk in held if pd.isna(fr[tk]))
        if invested or nmiss > 0:
            base = wret + [-1.0] * miss_held
            lb = (sum(base) + (-1.0) * nmiss) / (len(base) + nmiss) if (len(base) + nmiss) > 0 else 0.0
        else:
            lb = 0.0
        res.append(dict(formation=str(t), hold=str(months[i + 1]), nmem=nmem, nsig=nsig, p90=p90, p10=p10,
                        nw=nw, nl=len(los), invested=invested, nheld=k, port=port, spy=spyr, ew=ew, rnd=rnd,
                        losers=lport, ls=(port - lport) if invested else 0.0,
                        lb_port=lb, miss_held=miss_held,
                        delist_exits=sum(1 for tk in held if status[tk] == 'delist_last')))
    R = pd.DataFrame(res)
    C = pd.DataFrame(cover, columns=['t', 'nmem', 'nsig'])
    R.to_csv(OUT + 'dev_costcheck_months.csv', index=False)

    def lb95(x):
        x = np.asarray(x); n = len(x)
        return x.mean() - 1.959964 * x.std(ddof=1) / np.sqrt(n)

    n = len(R)
    years = n / 12
    z = 1.959964 + 0.8416212
    out = {}
    out['n_months'] = n
    out['first_hold'] = R.hold.iloc[0]; out['last_hold'] = R.hold.iloc[-1]
    out['coverage_pct'] = round(100 * C.nsig.sum() / C.nmem.sum(), 3)
    out['coverage_by_year'] = {str(y): round(100 * g.nsig.sum() / g.nmem.sum(), 2)
                               for y, g in C.groupby(C.t.map(lambda x: x.year))}
    ex_spy = R.port - R.spy
    ex_rnd = R.port - R.rnd
    ex_ew = R.port - R.ew
    out['primary_long_only'] = dict(
        gross_pct=round(100 * R.port.mean(), 4),
        spy_pct=round(100 * R.spy.mean(), 4),
        excess_vs_spy_pct=round(100 * ex_spy.mean(), 4),
        random_pct=round(100 * R.rnd.mean(), 4),
        excess_vs_random_pct=round(100 * ex_rnd.mean(), 4),
        ew_pct=round(100 * R.ew.mean(), 4),
        excess_vs_ew_pct=round(100 * ex_ew.mean(), 4),
        lb95_excess_spy_pct=round(100 * lb95(ex_spy), 4),
        lb95_excess_random_pct=round(100 * lb95(ex_rnd), 4),
        invested_months=int(R.invested.sum()),
        cash_months=int((~R.invested).sum()),
        winner_stock_months=int(R.nheld.sum()),
        median_winners=float(R.nw.median()),
        loser_bound_gross_pct=round(100 * R.lb_port.mean(), 4),
        loser_bound_excess_spy_pct=round(100 * (R.lb_port - R.spy).mean(), 4),
        loser_bound_excess_random_pct=round(100 * (R.lb_port - R.rnd).mean(), 4),
        delist_exits=int(R.delist_exits.sum()),
        sd_excess_spy_pct=round(100 * ex_spy.std(ddof=1), 4),
        sd_excess_random_pct=round(100 * ex_rnd.std(ddof=1), 4),
    )
    ex2008 = R[~R.hold.str[:4].isin(['2008', '2009'])]
    out['ex_2008_09'] = dict(n=len(ex2008), gross_pct=round(100 * ex2008.port.mean(), 4),
                             excess_vs_spy_pct=round(100 * (ex2008.port - ex2008.spy).mean(), 4),
                             excess_vs_ew_pct=round(100 * (ex2008.port - ex2008.ew).mean(), 4),
                             excess_vs_random_pct=round(100 * (ex2008.port - ex2008.rnd).mean(), 4))
    out['secondary_long_short'] = dict(gross_pct=round(100 * R.ls.mean(), 4),
                                       loser_leg_pct=round(100 * R.losers.mean(), 4),
                                       median_losers=float(R.nl.median()))
    out['mde'] = dict(
        n_months=n, years=round(years, 3),
        mde_ir_annualized=round(z / np.sqrt(years), 4),
        mde_ir_per_month_convention=round(z / np.sqrt(n), 4),
        mde_excess_vs_spy_pct_per_month=round(100 * z * ex_spy.std(ddof=1) / np.sqrt(n), 4),
        mde_excess_vs_random_pct_per_month=round(100 * z * ex_rnd.std(ddof=1) / np.sqrt(n), 4),
    )
    # by year
    R['yr'] = R.hold.str[:4]
    out['by_year'] = {y: dict(port=round(100 * g.port.mean(), 3), spy=round(100 * g.spy.mean(), 3),
                              ex_spy=round(100 * (g.port - g.spy).mean(), 3),
                              ex_rnd=round(100 * (g.port - g.rnd).mean(), 3),
                              invested=int(g.invested.sum()))
                      for y, g in R.groupby('yr')}
    json.dump(out, open(OUT + 'costcheck.json', 'w'), indent=1)
    print(json.dumps(out, indent=1))

def spy_month(spy, d0, d1):
    a = spy[spy.index <= d0].iloc[-1]
    b = spy[spy.index <= d1].iloc[-1]
    return b / a - 1

if __name__ == '__main__':
    main()


def metrics():
    """Swing-style metrics for the primary long-only arm on dev. Costs charged as a full round trip
    (both sides) in every invested month, an upper bound that ignores overlap between months."""
    R = pd.read_csv(OUT + 'dev_costcheck_months.csv')
    spy = json.load(open(OUT + 'spy_raw.json'))['chart']['result'][0]
    s = pd.Series(spy['indicators']['adjclose'][0]['adjclose'],
                  index=pd.to_datetime(spy['timestamp'], unit='s').normalize()).dropna()
    at = lambda d: s[s.index <= d].iloc[-1]
    bh = at(pd.Timestamp('2015-12-31')) / at(pd.Timestamp('2004-12-31')) - 1
    out = {'spy_buy_hold_total_pct': round(100 * bh, 2),
           'spy_buy_hold_cagr_pct': round(100 * ((1 + bh) ** (1 / 11) - 1), 2)}
    for cost in [0.0, 0.0005, 0.0010, 0.0015]:
        r = R.port.copy()
        r[R.invested] = (1 + r[R.invested]) * (1 - cost) ** 2 - 1
        eq = (1 + r).cumprod().values
        eqv = np.r_[1.0, eq]
        dd = eq / np.maximum.accumulate(eqv)[1:] - 1
        wins, losses = r[r > 0], r[r < 0]
        streak, worst = 0, (0, 0.0, None, None)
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
        out['cost_%g_per_side' % cost] = dict(
            total_return_pct=round(100 * (eq[-1] - 1), 2),
            cagr_pct=round(100 * (eq[-1] ** (1 / 11) - 1), 2),
            max_dd_pct=round(100 * dd.min(), 2),
            win_rate_pct=round(100 * (r > 0).mean(), 2),
            avg_win_pct=round(100 * wins.mean(), 3),
            avg_loss_pct=round(100 * losses.mean(), 3),
            profit_factor=round(wins.sum() / -losses.sum(), 3),
            months=len(r), trade_count_stock_months=int(R.nheld.sum()), avg_hold_months=1,
            worst_losing_streak_months=worst[0],
            worst_streak_peak_to_trough_pct=round(100 * worst[1], 2),
            worst_streak_span='%s..%s' % (worst[2], worst[3]))
    ew = (1 + R.ew).prod() - 1
    out['ew_sp500_compounded_total_pct'] = round(100 * ew, 2)
    out['ew_sp500_cagr_pct'] = round(100 * ((1 + ew) ** (1 / 11) - 1), 2)
    out['cash_months'] = R.hold[~R.invested].tolist()
    json.dump(out, open(OUT + 'metrics.json', 'w'), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == '__main__' and '--metrics' in sys.argv:
    metrics()
