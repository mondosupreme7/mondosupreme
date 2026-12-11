"""Scorer for PREREGISTRATION-etf-trend-2026-12-11.md (forward-only ETF trend rule). Paper only, not advice.
Rule: at each month-end close, each of SPY QQQ IWM TLT GLD is held at 20% of equity if its close is above its 200-day SMA
(that close included), else that sleeve is cash at 0%. Trades fill at the next session's open. Rebalance monthly to
20% targets; no stops. Costs on traded notional: 0.05% per side + half the Corwin-Schultz rolling spread per side.
Benchmark: 100% SPY bought at the first forward open, held (one-side entry cost, same cost model).
Data: Alpaca SIP daily bars, adjustment=all (dividends and splits in prices for both legs).

    python3 etf_trend.py forward [--interim]     score 2026-12-14 .. FORWARD_END (refuses before then unless --interim)
    python3 etf_trend.py sanity START END        code check only on a past window; printed and saved as NOT EVIDENCE
"""
import hashlib, json, os, sys, urllib.parse, urllib.request
from pathlib import Path
import numpy as np, pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from r2lib import corwin_schultz  # noqa: E402

UNIVERSE = ['SPY', 'QQQ', 'IWM', 'TLT', 'GLD']
WEIGHT, SMA, SLIP = 0.20, 200, 0.0005
FORWARD_START, FORWARD_END = '2026-12-14', '2027-12-31'     # >= 12 months; end is the first month-end on/after 2027-12-14
BLOCK, REPS, SEED = 21, 10000, 20261214
PREREG = HERE / 'PREREGISTRATION-etf-trend-2026-12-11.md'


def fetch(start, end):
    """Daily SIP bars for the universe. Keys from the environment; never printed."""
    h = {'APCA-API-KEY-ID': os.environ['ALPACA_API_KEY_ID'], 'APCA-API-SECRET-KEY': os.environ['ALPACA_API_SECRET_KEY']}
    rows, tok = [], None
    while True:
        q = dict(symbols=','.join(UNIVERSE), timeframe='1Day', start=start, end=end, limit=10000, feed='sip', adjustment='all')
        if tok: q['page_token'] = tok
        req = urllib.request.Request('https://data.alpaca.markets/v2/stocks/bars?' + urllib.parse.urlencode(q), headers=h)
        o = json.load(urllib.request.urlopen(req, timeout=60))
        for s, bs in (o.get('bars') or {}).items():
            rows += [(s, b['t'][:10], b['o'], b['h'], b['l'], b['c']) for b in bs]
        tok = o.get('next_page_token')
        if not tok: break
    return pd.DataFrame(rows, columns=['sym', 'date', 'o', 'h', 'l', 'c'])


def frames(d):
    O, H, Lw, C = (d.pivot(index='date', columns='sym', values=k).sort_index()[UNIVERSE] for k in 'ohlc')
    spread = pd.DataFrame({s: pd.Series(corwin_schultz(H[s], Lw[s], C[s]), index=C.index).rolling(21, min_periods=10).mean().shift(1)
                           for s in UNIVERSE})
    return O, C, spread.fillna(0.0)


def simulate(d, start, end):
    """Daily close-to-close equity for the strategy and the SPY benchmark over [start, end], both starting at 1.0
    and entering at the open of the first session >= start (using the latest month-end signal before it)."""
    O, C, SP = frames(d)
    sma = C.rolling(SMA).mean()
    days = C.index[(C.index >= start) & (C.index <= end)]
    month_end = C.index.to_series().groupby(C.index.str[:7]).transform('max') == C.index
    sig_days = C.index[month_end.values]
    target = {}
    for t in sig_days:
        target[t] = {s: (WEIGHT if C.at[t, s] > sma.at[t, s] else 0.0) for s in UNIVERSE}
    cash, sh = 1.0, {s: 0.0 for s in UNIVERSE}
    bcash, bsh = 1.0, 0.0
    eq, beq, log = [], [], []
    prev_sig = [t for t in sig_days if t < days[0]]
    pending = target[prev_sig[-1]] if prev_sig else None
    for i, t in enumerate(days):
        if pending is not None:             # fill at this open
            val = cash + sum(sh[s] * O.at[t, s] for s in UNIVERSE)
            for s in UNIVERSE:
                want = pending[s] * val / O.at[t, s]
                dq = want - sh[s]
                if abs(dq) > 1e-12:
                    notional = abs(dq) * O.at[t, s]
                    cost = notional * (SLIP + SP.at[t, s] / 2)
                    cash -= dq * O.at[t, s] + cost; sh[s] = want
                    log.append(dict(date=t, sym=s, side='buy' if dq > 0 else 'sell', notional=round(notional, 6), cost=round(cost, 8)))
            pending = None
        if i == 0:
            bsh = 1.0 / (O.at[t, 'SPY'] * (1 + SLIP + SP.at[t, 'SPY'] / 2)); bcash = 0.0
        eq.append(cash + sum(sh[s] * C.at[t, s] for s in UNIVERSE)); beq.append(bcash + bsh * C.at[t, 'SPY'])
        if t in target and i + 1 < len(days):
            pending = target[t]
    return pd.DataFrame({'strategy': eq, 'spy': beq}, index=days), pd.DataFrame(log)


def sharpe(r):
    sd = r.std(ddof=1)
    return float(r.mean() / sd * np.sqrt(252)) if sd > 0 else float('nan')


def mdd(r):
    e = np.cumprod(1 + np.asarray(r)); return float((1 - e / np.maximum.accumulate(e)).max())


def evaluate(E):
    """Paired circular moving-block bootstrap (block BLOCK days, REPS draws, SEED) of daily returns.
    dSharpe = Sharpe(strategy) - Sharpe(SPY); dMDD = MDD(SPY) - MDD(strategy). Pass = both one-sided 95% lower
    bounds (5th percentiles) > 0, which implies both observed values > 0."""
    R = E.pct_change().dropna()
    # first day's return from the open entry: include it by prepending equity 1.0
    R = pd.concat([E.iloc[[0]] / 1.0 - 1, R])
    a, b = R.strategy.values, R.spy.values
    n = len(a); rng = np.random.default_rng(SEED)
    k = int(np.ceil(n / BLOCK)); ds, dm = [], []
    for _ in range(REPS):
        idx = (rng.integers(0, n, size=k)[:, None] + np.arange(BLOCK)[None, :]).ravel()[:n] % n
        ds.append(sharpe(pd.Series(a[idx])) - sharpe(pd.Series(b[idx]))); dm.append(mdd(b[idx]) - mdd(a[idx]))
    ds, dm = np.array(ds), np.array(dm)
    obs = dict(sharpeStrategy=sharpe(R.strategy), sharpeSPY=sharpe(R.spy), mddStrategy=mdd(a), mddSPY=mdd(b),
               totalReturnStrategy=float(E.strategy.iloc[-1] - 1), totalReturnSPY=float(E.spy.iloc[-1] - 1))
    lb_s, lb_m = float(np.nanpercentile(ds, 5)), float(np.nanpercentile(dm, 5))
    checks = {'dSharpe 5th pct > 0': lb_s > 0, 'dMDD 5th pct > 0': lb_m > 0}
    return dict(sessions=int(n), observed={k: round(v, 4) for k, v in obs.items()},
                dSharpe=dict(obs=round(obs['sharpeStrategy'] - obs['sharpeSPY'], 4), p5=round(lb_s, 4), pGt0=round(float((ds > 0).mean()), 4)),
                dMDD=dict(obs=round(obs['mddSPY'] - obs['mddStrategy'], 4), p5=round(lb_m, 4), pGt0=round(float((dm > 0).mean()), 4)),
                checks=checks, PASS=all(checks.values()))


def main(argv):
    sha = hashlib.sha256(PREREG.read_bytes()).hexdigest() if PREREG.exists() else None
    if argv[:1] == ['sanity'] and len(argv) == 3:
        start, end = argv[1], argv[2]
        assert end < FORWARD_START, 'sanity runs must end before the forward window'
        d = fetch((pd.Timestamp(start) - pd.DateOffset(days=330)).strftime('%Y-%m-%d'), end)
        E, log = simulate(d, start, end); res = evaluate(E)
        res.update(label='SANITY CHECK ONLY - NOT EVIDENCE. Past window, used to check the code runs.', window=[start, end],
                   trades=int(len(log)), costPaid=round(float(log.cost.sum()), 6) if len(log) else 0, preregSha256=sha)
        json.dump(res, open(HERE / 'etf_trend_sanity_NOT_EVIDENCE.json', 'w'), indent=1)
        print(json.dumps(res, indent=1)); return 0
    if argv[:1] == ['forward']:
        today = pd.Timestamp.now(tz='America/New_York').strftime('%Y-%m-%d')
        interim = '--interim' in argv
        if today <= FORWARD_END and not interim:
            print(f'Forward window runs {FORWARD_START} to {FORWARD_END}; final scoring waits. Use --interim for a labeled look.'); return 1
        d = fetch('2025-12-01', min(today, FORWARD_END))
        E, log = simulate(d, FORWARD_START, FORWARD_END); res = evaluate(E)
        res.update(label=('INTERIM - not a verdict' if today <= FORWARD_END else 'FINAL'), window=[FORWARD_START, str(E.index[-1])],
                   trades=int(len(log)), preregSha256=sha)
        print(json.dumps(res, indent=1)); return 0
    print(__doc__); return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
