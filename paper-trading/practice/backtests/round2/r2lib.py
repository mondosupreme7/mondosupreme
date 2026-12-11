"""Round 2 shared helpers: SPY regime tags, Corwin-Schultz spread proxy, day-clustered bootstrap.
Measurement only. Paper only, not advice. No orders, no gate changes."""
import os
import numpy as np
import pandas as pd

PANEL = os.environ.get('R2_PANEL', '/workspace/dt-backtest/data/daily_sip.pkl')        # Alpaca SIP daily, adjustment=all
PANEL_EXT = os.environ.get('R2_PANEL_EXT', '/workspace/dt-backtest/data/daily_sip_ext.pkl')
TEST = ('2025-07-01', '2026-11-30')
SEED = 20261211


def load_panel(symbols=None):
    d = pd.read_pickle(PANEL)
    if os.path.exists(PANEL_EXT):
        d = pd.concat([d, pd.read_pickle(PANEL_EXT)]).drop_duplicates(['sym', 'date'], keep='last')
    if symbols is not None:
        d = d[d.sym.isin(set(symbols))]
    return d.sort_values(['sym', 'date']).reset_index(drop=True)


def spy_regime(panel):
    """Per session D: SPY prior close (D-1) vs its 200-day SMA through D-1, and 20-day realized vol through D-1.
    Nothing from day D is used, so the tag is known before the open."""
    s = panel[panel.sym == 'SPY'].set_index('date')['c'].sort_index()
    sma = s.rolling(200).mean()
    rv = np.log(s).diff().rolling(20).std() * np.sqrt(252)
    out = pd.DataFrame({'prevClose': s.shift(1), 'prevSma200': sma.shift(1), 'prevRv20': rv.shift(1)})
    out['above200'] = out.prevClose > out.prevSma200
    return out


def vol_terciles(regime, start, end):
    """Tercile cut points of prior-day RV20 over the sessions in [start, end]."""
    w = regime.loc[start:end, 'prevRv20'].dropna()
    return float(w.quantile(1 / 3)), float(w.quantile(2 / 3))


def tercile_label(x, cuts):
    if pd.isna(x):
        return None
    return 'low' if x <= cuts[0] else ('mid' if x <= cuts[1] else 'high')


def corwin_schultz(h, l, c):
    """Corwin & Schultz (2012) two-day high/low spread, with their overnight-gap adjustment.
    Returns the estimate for the pair (t-1, t), aligned on t. Negative pair estimates are set to 0."""
    h = np.asarray(h, float); l = np.asarray(l, float); c = np.asarray(c, float)
    n = len(h); out = np.full(n, np.nan)
    if n < 2:
        return out
    h0, l0, c0 = h[:-1], l[:-1], c[:-1]
    h1, l1 = h[1:].copy(), l[1:].copy()
    up = l1 > c0                     # gap up: shift day t down by the gap
    dn = h1 < c0                     # gap down: shift day t up
    adj = np.where(up, l1 - c0, np.where(dn, h1 - c0, 0.0))
    h1 = h1 - adj; l1 = l1 - adj
    with np.errstate(divide='ignore', invalid='ignore'):
        beta = np.log(h0 / l0) ** 2 + np.log(h1 / l1) ** 2
        gamma = np.log(np.maximum(h0, h1) / np.minimum(l0, l1)) ** 2
        k = 3 - 2 * np.sqrt(2)
        alpha = (np.sqrt(2 * beta) - np.sqrt(beta)) / k - np.sqrt(gamma / k)
        s = 2 * (np.exp(alpha) - 1) / (1 + np.exp(alpha))
    s = np.where(np.isfinite(s), np.maximum(s, 0.0), np.nan)
    out[1:] = s
    return out


def rolling_spread(panel, window=21, min_pairs=10):
    """Per symbol, per session D: mean CS pair estimate over the `window` pairs ending at D-1 (point in time).
    Returns DataFrame [sym, date, spread] where spread is a fraction of price (0.01 = 1%)."""
    parts = []
    for sym, g in panel.groupby('sym', sort=False):
        if len(g) < 3:
            continue
        cs = pd.Series(corwin_schultz(g.h.values, g.l.values, g.c.values), index=g.date.values)
        roll = cs.rolling(window, min_periods=min_pairs).mean().shift(1)
        parts.append(pd.DataFrame({'sym': sym, 'date': g.date.values, 'spread': roll.values}))
    return pd.concat(parts, ignore_index=True)


def clustered_ci(dates, r, reps=10000, seed=SEED):
    """Mean R with a day-clustered bootstrap 95% CI (resample trade days with replacement; ratio of sums)."""
    df = pd.DataFrame({'d': list(dates), 'r': np.asarray(r, float)})
    if len(df) == 0:
        return dict(n=0, days=0, meanR=None, ci95=None)
    per = df.groupby('d')['r'].agg(['sum', 'count'])
    s, n = per['sum'].values, per['count'].values
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(s), size=(reps, len(s)))
    m = s[idx].sum(1) / n[idx].sum(1)
    return dict(n=int(len(df)), days=int(len(per)), meanR=round(float(df.r.mean()), 4),
                ci95=[round(float(np.percentile(m, 2.5)), 4), round(float(np.percentile(m, 97.5)), 4)])


# Test-window trade streams at 0.05% per side (the primary cost), one loader per study.
S1 = '/workspace/dt-backtest/results/trades_test_cov85.csv'
S2 = '/workspace/strategy-audit/paper-trading/practice/backtests/study2-gap/trades_gap_test.csv'
S4 = '/workspace/strategy-audit/paper-trading/practice/backtests/study4/trades_study4_test.csv'


def load_streams():
    """Unified columns: study, variant, date (entry session), symbol, side, entry, stop, exit, r."""
    out = []
    t = pd.read_csv(S1); t = t[t.cost == 0.0005]
    out.append(t.assign(study='study1')[['study', 'variant', 'date', 'symbol', 'side', 'entry', 'stop', 'exit', 'r']])
    t = pd.read_csv(S2); t = t[t.cost == 0.0005]
    out.append(t.assign(study='study2')[['study', 'variant', 'date', 'symbol', 'side', 'entry', 'stop', 'exit', 'r']])
    t = pd.read_csv(S4); t = t[t.cost == 0.0005]
    t = t.rename(columns={'entry_date': 'date'}); t['side'] = t.side.fillna('long')
    out.append(t.assign(study='study4')[['study', 'variant', 'date', 'symbol', 'side', 'entry', 'stop', 'exit', 'r']])
    return pd.concat(out, ignore_index=True)
