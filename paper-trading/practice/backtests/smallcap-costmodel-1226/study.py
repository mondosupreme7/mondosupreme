#!/usr/bin/env python3
"""Small-cap universe coverage and spread cost-model validation (smallcap-costmodel-1226).

Reads box-only data under /workspace/smallcap-universe/ (never committed).
Computes no strategy returns.

Stages:
  --coverage    coverage-by-year and liquidity-survivor tables from the episode-year panel
  --spreads     Corwin-Schultz and Abdi-Ranaldo 20-day estimators on the universe daily bars
  --validate    join sampled SIP quote spreads with prior-close estimators and summarize by bucket
Quote sampling itself was done once by a separate box script; its per-name-day summary is quotes/qspread_part*.csv.
"""
import json, sys
import numpy as np, pandas as pd

D = '/workspace/smallcap-universe/'
K = 1.5
FLOOR = 0.001


def cs_spread(h, l):
    n = len(h)
    out = np.full(n, np.nan)
    if n < 2:
        return out
    with np.errstate(divide='ignore', invalid='ignore'):
        hl = np.log(h / l) ** 2
        beta = hl[:-1] + hl[1:]
        gamma = np.log(np.maximum(h[:-1], h[1:]) / np.minimum(l[:-1], l[1:])) ** 2
        k = 3 - 2 * np.sqrt(2)
        alpha = (np.sqrt(2 * beta) - np.sqrt(beta)) / k - np.sqrt(gamma / k)
        s = 2 * (np.exp(alpha) - 1) / (1 + np.exp(alpha))
    out[1:] = np.maximum(np.where(np.isfinite(s), s, np.nan), 0)
    return out


def ar_terms(h, l, c):
    lc = np.log(c)
    eta = (np.log(h) + np.log(l)) / 2
    out = np.full(len(c), np.nan)
    if len(c) >= 2:
        out[:-1] = 4 * (lc[:-1] - eta[:-1]) * (lc[:-1] - eta[1:])
    return out


def cost_side(cs20, sigma20, order_usd, adv_usd):
    h = cs20 / 2
    impact = 0.10 * sigma20 * np.sqrt(order_usd / adv_usd)
    return np.maximum(FLOOR, K * h + impact)


def coverage():
    ey = pd.read_parquet(D + 'episode_year.parquet')
    c = ey[ey.label == 'common']
    rows = []
    for y, g in c.groupby('year'):
        r = dict(year=int(y), names=len(g))
        if y >= 2016:
            ok = g.nbars >= 20
            r.update(bars20=int(ok.sum()), share_bars20=round(ok.mean(), 4))
        rows.append(r)
    print(pd.DataFrame(rows).to_string(index=False))
    print(pd.read_csv(D + 'liquidity_survivors_by_year.csv').to_string(index=False))


def spreads():
    P = pd.read_parquet(D + 'spread_panel.parquet')
    P['year'] = P.date.dt.year
    d = P[P.year <= 2020].dropna(subset=['cs20', 'adv20'])
    d = d.assign(bucket=pd.cut(d.adv20, [0, 1e6, 5e6, 20e6, 1e12], labels=['<1M', '1-5M', '5-20M', '>20M']))
    print((d.groupby('bucket', observed=True).cs20.median() / 2 * 100).round(4).rename('median CS half-spread %').to_string())


def validate():
    M = pd.read_csv(D + 'validation_namedays.csv')
    V = M.dropna(subset=['q_spread_tw', 'cs20_prev', 'ar20_prev', 'px20_prev', 'adv20_prev']).copy()
    V['qh'] = V.q_spread_tw / 2
    V['csh'] = V.cs20_prev / 2
    V['bucket'] = pd.cut(V.adv20_prev, [0, 1e6, 5e6, 20e6, 1e12], labels=['<1M', '1-5M', '5-20M', '>20M'])
    V['model'] = np.maximum(FLOOR, K * V.csh)

    def s(g):
        return pd.Series(dict(n=len(g), quoted_half_med_pct=100 * g.qh.median(), cs_half_med_pct=100 * g.csh.median(),
                              model_med_pct=100 * g.model.median(), model_ge_quoted=(g.model >= g.qh).mean(),
                              spearman=g[['csh', 'qh']].corr(method='spearman').iloc[0, 1]))
    print('valid name-days', len(V))
    print(s(V).round(4).to_string())
    print(V.groupby('bucket', observed=True).apply(s).round(4).to_string())
    out = dict(n=int(len(V)), overall=s(V).round(5).to_dict(),
               by_adv={str(k): v.round(5).to_dict() for k, v in V.groupby('bucket', observed=True).apply(s).iterrows()})
    json.dump(out, open(D + 'validation_summary.json', 'w'), indent=1)


if __name__ == '__main__':
    arg = sys.argv[1] if len(sys.argv) > 1 else '--validate'
    {'--coverage': coverage, '--spreads': spreads, '--validate': validate}[arg]()
