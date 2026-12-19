#!/usr/bin/env python3
"""Low-volatility quintile of point-in-time S&P 500 members vs SPY. PAPER ONLY, simulated money, not advice.
Pre-registration: PREREG.md (committed before any result), Addenda A and B override the body.

Pipeline (one script), run in this order:
  python3 study.py panel     -> builds total-return price panels from the recorded inputs, writes data/panel.pkl
  python3 study.py coverage  -> member-month price coverage and lookback-eligibility share per year (counts only)
  python3 study.py te        -> P0 tracking error vs SPY and MDE (information ratio), BEFORE any performance number
  python3 study.py dev       -> dev 2016-01..2020-12 screen (raw and B.2 bounded), P1/P4/P5 descriptive
  python3 study.py test      -> test 2021-01..2026-11, only if dev passed (refuses otherwise)

Inputs (recorded in sources.json):
  - Alpaca SIP daily bars, adjustment=all (split + dividend), 2016-01-04..2026-12-17, downloaded to data/sip_all
  - Stock Trader delisted backfill /workspace/stock-trader/breadth-count/alpaca_missing/all.json (Alpaca, adjustment=all)
  - Yahoo v8 chart API adjclose (+ quote open scaled by adjclose/close) for dates before 2016-01-04 and for names
    missing from SIP: data/yahoo, data/yahoo_dash (BRK.B, BF.B), /workspace/stock-trader/dojidad-count/yahoo
  - S&P 500 membership snapshots /workspace/stock-trader/dojidad-count/sp500_hist.csv (fja05680/sp500)
  - ^IRX 13-week T-bill yield (Yahoo), /workspace/backtest-rigor/data/%5EIRX.json, for excess-return Sharpe
Downloads live outside git (/workspace/lowvol/data). Per-month dumps go to results/ (git-ignored).

Mechanics (fixed by PREREG section 3 and Addendum A.3):
  - Rebalance date d = last trading session of each month, 2015-12-31 .. 2026-10-30 (131 holding months).
  - Eligible = PIT member on d, priced on d (bar within 7 days), with >= 240 daily returns in the 252 sessions ending d.
  - Signal uses closes up to d. Trade at the open of the next session. Holding month runs open-to-open.
  - Positions drift within the month; at the next trade open the book is reset to target weights.
  - A held name with no bar at the exit open (stopped trading) exits at its last available close; proceeds sit in
    cash until the next rebalance. Cost is charged on that sale.
  - Cost = c x traded notional, traded notional = sum |target value - drifted value| over names (buys and sells),
    including the initial buy from cash. SPY pays the initial buy only (buy and hold).
  - Sharpe = mean/sd of monthly excess returns over T-bills, x sqrt(12). Max drawdown on daily closes.
"""
import sys, os, glob, json, csv, bisect, pickle, datetime
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = '/workspace/lowvol/data'
ST = '/workspace/stock-trader'
RES = os.path.join(HERE, 'results')
os.makedirs(RES, exist_ok=True)
COSTS = [0.0005, 0.0010, 0.0015]
VERDICT_COST = 0.0010
DEV = ('2016-01', '2020-12')
TEST = ('2021-01', '2026-11')


def _yahoo(sym):
    for f in (f'{DATA}/yahoo/{sym}.json', f'{DATA}/yahoo_dash/{sym}.json',
              f"{ST}/dojidad-count/yahoo/{sym.replace('.', '-')}.json"):
        if not os.path.exists(f):
            continue
        try:
            r = (json.load(open(f)).get('chart') or {}).get('result')
        except Exception:
            continue
        if not r or not r[0].get('timestamp'):
            continue
        r = r[0]
        q = r['indicators']['quote'][0]
        adj = r['indicators'].get('adjclose', [{}])[0].get('adjclose')
        if adj is None:
            continue
        idx = [datetime.datetime.fromtimestamp(t, datetime.timezone.utc).date().isoformat() for t in r['timestamp']]
        df = pd.DataFrame({'o': q['open'], 'c': q['close'], 'a': adj}, index=idx, dtype=float)
        df = df[~df.index.duplicated()].dropna(subset=['a'])
        df['ao'] = df['o'] * df['a'] / df['c']
        return df[['ao', 'a']].rename(columns={'ao': 'open', 'a': 'close'})
    return None


def build_panel():
    A = {}
    for f in sorted(glob.glob(f'{DATA}/sip_all/*.json')):
        A.update(json.load(open(f)))
    M = json.load(open(f'{ST}/breadth-count/alpaca_missing/all.json'))
    h = list(csv.DictReader(open(f'{ST}/dojidad-count/sp500_hist.csv')))
    snap_dates = [x['date'] for x in h]
    snaps = [set(x['tickers'].split(',')) for x in h]
    last_member = {}
    for d, s in zip(snap_dates, snaps):
        for t in s:
            last_member[t] = d
    end_snapshot = snap_dates[-1]

    def members_on(d):
        k = bisect.bisect_right(snap_dates, d) - 1
        return snaps[max(k, 0)]

    cal = [b[0] for b in A['SPY']]
    spy_y = _yahoo('SPY')
    pre = [d for d in spy_y.index if '2014-06-01' <= d < '2016-01-04']
    cal = pre + cal
    uni = sorted(set().union(*[snaps[i] for i, d in enumerate(snap_dates) if d >= '2014-06-01']) | {'SPY', 'SPLV', 'USMV'})
    O, C, src = {}, {}, {}
    reused = []
    for s in uni:
        parts_o, parts_c, used = [], [], []
        sip = A.get(s) if s in A else M.get(s)
        sipname = 'alpaca_sip_all' if s in A else ('alpaca_backfill_all' if s in M else None)
        # ticker reuse guard: a series that starts after the symbol's last membership snapshot is a different company
        if sip and s not in ('SPY', 'SPLV', 'USMV') and last_member.get(s, end_snapshot) < end_snapshot:
            lm = last_member[s]
            if sip[0][0] > (pd.Timestamp(lm) + pd.Timedelta(days=10)).date().isoformat():
                reused.append(s); sip = None
        y = _yahoo(s)
        if sip:
            df = pd.DataFrame(sip, columns=['d', 'o', 'h', 'l', 'c', 'v']).drop_duplicates('d').set_index('d')
            df = df[df.index >= '2016-01-04']
            parts_o.append(df['o'].astype(float)); parts_c.append(df['c'].astype(float)); used.append(sipname)
        if y is not None:
            ypre = y[y.index < '2016-01-04']
            if len(ypre):
                scale = 1.0
                if sip:
                    common = [d for d in y.index if d >= '2016-01-04' and d in df.index][:5]
                    if common:
                        scale = float(np.median([df.loc[d, 'c'] / y.loc[d, 'close'] for d in common]))
                parts_o.append(ypre['open'] * scale); parts_c.append(ypre['close'] * scale); used.append('yahoo_v8_adjclose')
            if not sip:
                ypost = y[y.index >= '2016-01-04']
                if len(ypost) and s not in reused:
                    parts_o.append(ypost['open']); parts_c.append(ypost['close']); used.append('yahoo_v8_adjclose')
        if not parts_c:
            continue
        o = pd.concat(parts_o); c = pd.concat(parts_c)
        O[s] = o[~o.index.duplicated()].sort_index()
        C[s] = c[~c.index.duplicated()].sort_index()
        src[s] = '+'.join(used)
    OP = pd.DataFrame(O).reindex(cal)
    CL = pd.DataFrame(C).reindex(cal)
    # missing opens: use close
    OP = OP.fillna(CL)
    irx = json.load(open(f'{ST}/../backtest-rigor/data/%5EIRX.json'))['chart']['result'][0]
    rf = pd.Series(irx['indicators']['quote'][0]['close'],
                   index=[datetime.datetime.fromtimestamp(t, datetime.timezone.utc).date().isoformat() for t in irx['timestamp']],
                   dtype=float)
    rf = rf[~rf.index.duplicated()].sort_index()
    panel = dict(OP=OP, CL=CL, cal=cal, src=src, reused=reused, snap_dates=snap_dates, snaps=snaps, rf=rf)
    pickle.dump(panel, open(f'{DATA}/panel.pkl', 'wb'))
    json.dump(dict(sources=src, ticker_reuse_dropped=reused), open(os.path.join(HERE, 'sources.json'), 'w'), indent=0, sort_keys=True)
    print('panel', CL.shape, 'symbols', CL.shape[1], 'reused dropped', reused)


class Study:
    def __init__(self):
        p = pickle.load(open(f'{DATA}/panel.pkl', 'rb'))
        self.__dict__.update(p)
        self.cal = list(self.cal)
        self.ci = {d: i for i, d in enumerate(self.cal)}
        self.OPv = self.OP.values
        self.CLv = self.CL.values
        self.cols = {s: j for j, s in enumerate(self.CL.columns)}
        # valuation price: close, forward-filled up to 5 sessions (halts); last valid close kept for exits
        self.VAL = self.CL.ffill(limit=5)
        self.LASTC = self.CL.ffill()
        self.R = self.CL.ffill(limit=5).pct_change(fill_method=None)
        me = {}
        for d in self.cal:
            me[d[:7]] = d
        self.rebs = [me[k] for k in sorted(me) if '2015-12' <= k <= '2026-10']
        # exit of the last holding month (Nov 2026): open after the 2026-11-30 close
        self.final_exit = me['2026-11']
        rf = self.rf.reindex(self.cal).ffill().bfill()
        self.rfd = rf.values / 100.0 / 252.0

    def members_on(self, d):
        k = bisect.bisect_right(self.snap_dates, d) - 1
        return self.snaps[max(k, 0)]

    def rebalance_info(self, d):
        """Eligible members and signals at close of rebalance date d."""
        i = self.ci[d]
        mem = sorted(s for s in self.members_on(d) if s in self.cols)
        allmem = sorted(self.members_on(d))
        win = self.R.iloc[max(0, i - 251): i + 1]
        out = []
        for s in mem:
            j = self.cols[s]
            # priced on d: a close on d or within the previous 7 calendar days
            k = i
            priced = False
            while k >= 0 and (pd.Timestamp(d) - pd.Timestamp(self.cal[k])).days <= 7:
                if not np.isnan(self.CLv[k, j]):
                    priced = True; break
                k -= 1
            r = win[s].dropna()
            nret = len(r)
            elig = priced and nret >= 240 and len(win) >= 240
            vol = r.std(ddof=1) if nret >= 2 else np.nan
            out.append(dict(sym=s, priced=priced, nret=nret, elig=elig, vol=vol))
        df = pd.DataFrame(out).set_index('sym') if out else pd.DataFrame(columns=['priced', 'nret', 'elig', 'vol'])
        return allmem, df

    def signals(self, d, df):
        i = self.ci[d]
        el = df[df.elig].copy()
        spy = self.R['SPY'].iloc[max(0, i - 251): i + 1]
        betas, mom = {}, {}
        for s in el.index:
            x = self.R[s].iloc[max(0, i - 251): i + 1]
            z = pd.concat([x, spy], axis=1).dropna()
            betas[s] = np.cov(z.iloc[:, 0], z.iloc[:, 1], ddof=1)[0, 1] / z.iloc[:, 1].var(ddof=1) if len(z) > 30 else np.nan
            a, b = i - 252, i - 21
            if a >= 0 and not np.isnan(self.LASTC.iloc[a][s]) and not np.isnan(self.LASTC.iloc[b][s]):
                mom[s] = self.LASTC.iloc[b][s] / self.LASTC.iloc[a][s] - 1
            else:
                mom[s] = np.nan
        el['beta'] = pd.Series(betas)
        el['mom'] = pd.Series(mom)
        return el

    # ---------- portfolios ----------
    def targets(self, variant, el):
        n = len(el)
        k = max(1, int(round(n * 0.2)))
        if variant in ('P0', 'P1'):
            sel = el['vol'].nsmallest(k)
            if variant == 'P0':
                w = pd.Series(1.0 / len(sel), index=sel.index)
            else:
                iv = 1.0 / sel
                w = iv / iv.sum()
        elif variant == 'P4':
            sel = el['beta'].dropna().nsmallest(k)
            w = pd.Series(1.0 / len(sel), index=sel.index)
        elif variant == 'P5':
            m = el['mom'].dropna()
            top = m.nlargest(int(round(len(m) * 0.5))).index
            kk = max(1, int(round(len(top) * 0.2)))
            sel = el.loc[top, 'vol'].nsmallest(kk)
            w = pd.Series(1.0 / len(sel), index=sel.index)
        else:
            raise ValueError(variant)
        return w

    def simulate(self, picker, cost, record_daily=True):
        """picker(reb_index, d, eligible_df) -> target weight Series (or None to hold cash).
        Returns monthly DataFrame and daily equity Series."""
        cash = 1.0
        units = {}
        last_px = {}
        rows, daily = [], []
        for t, d in enumerate(self.rebs):
            i = self.ci[d]
            e = i + 1  # trade at next session open
            allmem, df = self.info_cache(d)
            el = self.signals(d, df)
            w = picker(t, d, el)
            # a selected name with no bar at the trade open (stopped trading between the ranking close and the open)
            # cannot be bought: drop it and renormalize the remaining weights (hit P4 only: SCG 2019-01, CTXS 2022-10)
            if w is not None and len(w):
                ok = [s_ for s_ in w.index if not (np.isnan(self.OPv[e, self.cols[s_]]) and np.isnan(self.CLv[e, self.cols[s_]]))]
                if len(ok) < len(w):
                    w = w[ok] / w[ok].sum()
            # value at trade open
            val = {}
            stopped_sale = 0.0
            for s, u in units.items():
                j = self.cols[s]
                px = self.OPv[e, j]
                if np.isnan(px):
                    px = self.LASTC.iloc[e - 1, j] if e >= 1 else np.nan
                    stopped_sale += u * px
                val[s] = u * px
            V = cash + sum(val.values())
            # stopped names become cash at the exit (already valued at last close)
            tgt = {s: w[s] * V for s in w.index} if w is not None else {}
            traded = sum(abs(tgt.get(s, 0.0) - val.get(s, 0.0)) for s in set(tgt) | set(val))
            c = cost * traded
            V2 = V - c
            units = {}
            for s, tv in tgt.items():
                j = self.cols[s]
                px = self.OPv[e, j]
                if np.isnan(px):
                    px = self.CLv[e, j]
                units[s] = tv * (V2 / V) / px
            cash = V2 - sum(tv * (V2 / V) for tv in tgt.values())
            # end of holding month = next trade open (or last session close for the final month)
            if t + 1 < len(self.rebs):
                x = self.ci[self.rebs[t + 1]] + 1
                end_is_open = True
            elif self.final_exit in self.ci and self.ci[self.final_exit] + 1 < len(self.cal):
                x = self.ci[self.final_exit] + 1
                end_is_open = True
            else:
                x = len(self.cal) - 1
                end_is_open = False
            # daily marks from entry open (after trade) to the day before exit
            if record_daily:
                daily.append((self.cal[e], V2))
                for dd in range(e + 1, x):
                    v = cash
                    for s, u in units.items():
                        p = self.VAL.iloc[dd, self.cols[s]]
                        if np.isnan(p):
                            p = self.LASTC.iloc[dd, self.cols[s]]
                        v += u * p
                    daily.append((self.cal[dd], v))
            # value at exit
            ve = cash
            for s, u in units.items():
                j = self.cols[s]
                if end_is_open and not np.isnan(self.OPv[x, j]):
                    p = self.OPv[x, j]
                elif end_is_open:
                    p = self.LASTC.iloc[x - 1, j]
                else:
                    p = self.VAL.iloc[x, j]
                    if np.isnan(p):
                        p = self.LASTC.iloc[x, j]
                ve += u * p
            rf = float(np.prod(1 + self.rfd[e:x]) - 1) if x > e else 0.0
            rows.append(dict(reb=d, hold=self.cal[e][:7], start=self.cal[e], end=self.cal[x], V_before=V, V_after_cost=V2,
                             V_end=ve, ret=ve / V - 1, gross=ve / V2 - 1 if V2 > 0 else np.nan, traded=traded / V if V else 0,
                             cost=c / V if V else 0, n=len(tgt), rf=rf, eligible=len(el), members=len(allmem)))
        mon = pd.DataFrame(rows)
        dl = pd.Series([v for _, v in daily], index=[d for d, _ in daily]) if record_daily else None
        return mon, dl

    _ic = {}
    def info_cache(self, d):
        if d not in self._ic:
            self._ic[d] = self.rebalance_info(d)
        return self._ic[d]


def spy_picker_factory(S):
    def pick(t, d, el):
        return pd.Series({'SPY': 1.0})
    return pick


def variant_picker(S, variant):
    def pick(t, d, el):
        return S.targets(variant, el)
    return pick


def stats(mon, daily, lo, hi):
    m = mon[(mon.hold >= lo) & (mon.hold <= hi)]
    n = len(m)
    growth = float(np.prod(1 + m.ret))
    cagr = growth ** (12.0 / n) - 1
    ex = m.ret.values - m.rf.values
    sharpe = ex.mean() / ex.std(ddof=1) * np.sqrt(12)
    # daily max drawdown within the window (plus the entry value)
    d0, d1 = m.start.iloc[0], m.end.iloc[-1]
    dl = daily[(daily.index >= d0) & (daily.index <= d1)]
    # include exit value of last month
    dd = dl / dl.cummax() - 1
    vol = m.ret.std(ddof=1) * np.sqrt(12)
    return dict(months=n, cagr=cagr, sharpe=sharpe, vol=vol, maxdd_daily=float(dd.min()), total=growth - 1)


def window_months(mon, lo, hi):
    return mon[(mon.hold >= lo) & (mon.hold <= hi)]

def coverage(S):
    rows = []
    for d in S.rebs:
        allmem, df = S.info_cache(d)
        priced = int(df.priced.sum()) if len(df) else 0
        elig = int(df.elig.sum()) if len(df) else 0
        k = max(1, int(round(elig * 0.2)))
        rows.append(dict(reb=d, hold=S.cal[S.ci[d] + 1][:7], members=len(allmem), with_any_price=len(df), priced=priced,
                         eligible=elig, quintile_n=k))
    C = pd.DataFrame(rows)
    C['price_cov'] = C.priced / C.members
    C['elig_share'] = C.eligible / C.members
    C.to_csv(os.path.join(RES, 'coverage_monthly.csv'), index=False)
    C['year'] = C.hold.str[:4]
    Y = C.groupby('year').apply(lambda g: pd.Series(dict(months=len(g), member_months=int(g.members.sum()),
        price_cov=g.priced.sum() / g.members.sum(), elig_share=g.eligible.sum() / g.members.sum(),
        min_month_elig_share=g.elig_share.min(), mean_quintile_n=g.quintile_n.mean())), include_groups=False)
    Y.round(4).to_csv(os.path.join(HERE, 'coverage_by_year.csv'))
    print(Y.round(4).to_string())
    print(C[C.elig_share < 0.9][['reb', 'hold', 'members', 'priced', 'eligible', 'elig_share']].round(3).to_string())


def run_cached(S, name, cost, picker=None):
    f = os.path.join(RES, f'mon_{name}_{cost:.4f}.csv')
    g = os.path.join(RES, f'daily_{name}_{cost:.4f}.csv')
    if os.path.exists(f) and os.path.exists(g):
        mon = pd.read_csv(f); dl = pd.read_csv(g, index_col=0).iloc[:, 0]
        return mon, dl
    mon, dl = S.simulate(picker, cost)
    mon.to_csv(f, index=False); dl.to_csv(g)
    return mon, dl


def te(S):
    """Tracking error and MDE, computed and written before any performance number is produced."""
    out = dict(note='Computed before any P0 performance statistic. TE = annualized SD of monthly P0 minus SPY returns, '
                    'gross of costs (cost level barely matters for TE). MDE for an information ratio = 2.8 / sqrt(years).',
               windows={})
    for cost in COSTS:
        p0, _ = run_cached(S, 'P0', cost, variant_picker(S, 'P0'))
        sp, _ = run_cached(S, 'SPY', cost, spy_picker_factory(S))
        for lab, (lo, hi) in {'dev_2016_2020': DEV, 'test_2021_2026_11': TEST, 'full_2016_2026_11': ('2016-01', '2026-11')}.items():
            a = window_months(p0, lo, hi); b = window_months(sp, lo, hi)
            ex = a.gross.values - b.gross.values
            yrs = len(a) / 12.0
            tev = float(np.std(ex, ddof=1) * np.sqrt(12))
            mde = 2.8 / np.sqrt(yrs)
            out['windows'].setdefault(lab, {})[f'{cost:.4f}'] = dict(months=len(a), years=round(yrs, 3), tracking_error_ann=tev,
                                                                   mde_information_ratio=mde, mde_excess_return_ann=mde * tev,
                                                                   corr=float(np.corrcoef(a.gross, b.gross)[0, 1]))
    json.dump(out, open(os.path.join(HERE, 'mde_tracking_error.json'), 'w'), indent=1)
    for lab, v in out['windows'].items():
        x = v['0.0010']
        print(lab, 'months', x['months'], 'TE %.2f%%' % (100 * x['tracking_error_ann']), 'MDE IR %.2f' % x['mde_information_ratio'],
              'MDE excess %.2f%%/yr' % (100 * x['mde_excess_return_ann']), 'corr %.3f' % x['corr'])


def member_returns(S, d, syms):
    """Holding-month gross return of each name: next open after d to next open after the following rebalance;
    a name that stops trading exits at its last close."""
    t = S.rebs.index(d)
    e = S.ci[d] + 1
    nx = S.rebs[t + 1] if t + 1 < len(S.rebs) else S.final_exit
    x = S.ci[nx] + 1
    out = {}
    for s_ in syms:
        j = S.cols.get(s_)
        if j is None:
            continue
        p0 = S.OPv[e, j]
        if np.isnan(p0):
            p0 = S.CLv[e, j]
        if np.isnan(p0):
            continue
        p1 = S.OPv[x, j]
        if np.isnan(p1):
            p1 = S.LASTC.iloc[x - 1, j]
        out[s_] = p1 / p0 - 1
    return pd.Series(out, dtype=float)


def bounded(S, mon, cost):
    """Addendum B.2: in months where eligible share < 90%, add 20% of the ineligible members at equal weight,
    each earning that month's worst eligible-member return; the added sleeve pays a round trip of costs."""
    rows = []
    for _, r in mon.iterrows():
        d = r.reb
        allmem, df = S.info_cache(d)
        share = (df.elig.sum() if len(df) else 0) / len(allmem)
        rec = dict(hold=r.hold, reb=d, elig_share=share, ret_raw=r.ret, ret_bounded=r.ret, added=0.0, worst=np.nan)
        if share < 0.90:
            el = S.signals(d, df)
            w = S.targets('P0', el)
            mr = member_returns(S, d, list(el.index))
            worst = float(mr.min())
            inelig = len(allmem) - len(el)
            added = 0.2 * inelig
            n = len(w)
            sleeve = worst - 2 * cost
            rec.update(ret_bounded=(n * r.ret + added * sleeve) / (n + added), added=added, worst=worst, n=n)
        rows.append(rec)
    return pd.DataFrame(rows)


def stats_from_monthly(m, rf, daily=None):
    n = len(m)
    growth = float(np.prod(1 + m))
    ex = np.asarray(m) - np.asarray(rf)
    return dict(months=n, cagr=growth ** (12.0 / n) - 1, sharpe=ex.mean() / ex.std(ddof=1) * np.sqrt(12),
                vol=float(np.std(m, ddof=1) * np.sqrt(12)))


def dev(S):
    if not os.path.exists(os.path.join(HERE, 'mde_tracking_error.json')):
        raise SystemExit('run te first')
    res = dict(window='dev 2016-01..2020-12', verdict_cost=VERDICT_COST, costs={})
    table = []
    for cost in COSTS:
        sp, spd = run_cached(S, 'SPY', cost, spy_picker_factory(S))
        sps = stats(sp, spd, *DEV)
        for v in ['P0', 'P1', 'P4', 'P5']:
            mon, dl = run_cached(S, v, cost, variant_picker(S, v))
            st = stats(mon, dl, *DEV)
            table.append(dict(variant=v, cost=cost, **st))
            if v == 'P0':
                b = bounded(S, mon, cost)
                b.to_csv(os.path.join(RES, f'bounded_P0_{cost:.4f}.csv'), index=False)
                mm = window_months(mon, *DEV).merge(b[['hold', 'ret_bounded', 'added']], on='hold')
                bs = stats_from_monthly(mm.ret_bounded.values, mm.rf.values)
                # bounded drawdown: monthly, since the bound is defined per month
                eq = np.cumprod(1 + mm.ret_bounded.values)
                bs['maxdd_monthly'] = float((eq / np.maximum.accumulate(np.r_[1.0, eq])[1:] - 1).min())
                eqr = np.cumprod(1 + mm.ret.values)
                raw_mdd_m = float((eqr / np.maximum.accumulate(np.r_[1.0, eqr])[1:] - 1).min())
                table.append(dict(variant='P0_bounded', cost=cost, **bs))
                res['costs'][f'{cost:.4f}'] = dict(P0_raw=st, P0_bounded=bs, P0_raw_maxdd_monthly=raw_mdd_m, SPY=sps)
        spe = np.cumprod(1 + window_months(sp, *DEV).ret.values)
        table.append(dict(variant='SPY', cost=cost, **sps,
                          maxdd_monthly=float((spe / np.maximum.accumulate(np.r_[1.0, spe])[1:] - 1).min())))
    T = pd.DataFrame(table)
    T.to_csv(os.path.join(HERE, 'results_dev.csv'), index=False)
    v = res['costs']['0.0010']
    checks = dict(cagr_ok=bool(v['P0_bounded']['cagr'] >= v['SPY']['cagr'] - 0.01),
                  sharpe_ok=bool(v['P0_bounded']['sharpe'] >= v['SPY']['sharpe']))
    res['screen'] = dict(checks, passed=all(checks.values()),
                         rule='Addendum A.1 + B.2: bounded dev P0 CAGR >= SPY CAGR - 1.0 pt/yr AND bounded dev Sharpe >= SPY Sharpe, at 0.10%/side')
    json.dump(res, open(os.path.join(HERE, 'screen_dev.json'), 'w'), indent=1, default=float)
    print(T.round(4).to_string())
    print(json.dumps(res['screen']))


def test(S):
    sc = json.load(open(os.path.join(HERE, 'screen_dev.json')))
    if not sc['screen']['passed']:
        raise SystemExit('dev screen failed: test window stays untouched')
    raise SystemExit('test stage not implemented yet')


def describe(S):
    """Descriptive only: calendar-year dev returns, SPLV/USMV buy-and-hold on the dev window, P0 turnover."""
    out = {}
    rows = []
    for cost in COSTS:
        cols = {}
        for v in ['P0', 'P1', 'P4', 'P5', 'SPY']:
            mon, _ = run_cached(S, v, cost, variant_picker(S, v) if v != 'SPY' else spy_picker_factory(S))
            cols[v] = mon.set_index('hold').ret
        b = pd.read_csv(os.path.join(RES, f'bounded_P0_{cost:.4f}.csv')).set_index('hold')
        cols['P0_bounded'] = b.ret_bounded
        for etf in ['SPLV', 'USMV']:
            mon, _ = run_cached(S, etf, cost, (lambda e: (lambda t, d, el: pd.Series({e: 1.0})))(etf))
            cols[etf] = mon.set_index('hold').ret
        D = pd.DataFrame(cols)
        D = D[(D.index >= DEV[0]) & (D.index <= DEV[1])]
        Y = ((1 + D).groupby(D.index.str[:4]).prod() - 1)
        for y, r in Y.iterrows():
            rows.append(dict(year=y, cost=cost, **{k: float(v) for k, v in r.items()}))
        etfstats = {}
        for etf in ['SPLV', 'USMV']:
            mon, dl = run_cached(S, etf, cost)
            etfstats[etf] = stats(mon, dl, *DEV)
        out[f'{cost:.4f}'] = etfstats
        p0, _ = run_cached(S, 'P0', cost)
        m = window_months(p0, *DEV)
        out[f'{cost:.4f}']['P0_mean_traded_notional_per_rebalance_incl_initial'] = float(m.traded.mean())
        out[f'{cost:.4f}']['P0_mean_traded_notional_per_rebalance_excl_initial'] = float(m.traded.iloc[1:].mean())
    pd.DataFrame(rows).round(6).to_csv(os.path.join(HERE, 'dev_calendar_years.csv'), index=False)
    json.dump(out, open(os.path.join(HERE, 'descriptive_dev.json'), 'w'), indent=1, default=float)
    print(pd.DataFrame(rows).round(4).to_string())
    print(json.dumps(out, indent=1, default=float))


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    if cmd == 'panel':
        build_panel()
    else:
        S = Study()
        if cmd == 'coverage':
            coverage(S)
        elif cmd == 'te':
            te(S)
        elif cmd == 'dev':
            dev(S)
        elif cmd == 'describe':
            describe(S)
        elif cmd == 'test':
            test(S)
        else:
            raise SystemExit('usage: study.py panel|coverage|te|dev|test')


if __name__ == '__main__':
    main()
