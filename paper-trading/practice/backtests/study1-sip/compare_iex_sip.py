"""Build the IEX vs SIP comparison tables (markdown) from the summary json and trade csv files. Reporting only."""
import json, sys, os, numpy as np, pandas as pd
R_IEX = '/workspace/dt-backtest/results'; R_SIP = '/workspace/dt-backtest/results_sip'
VN = ['V0_baseline_v1.1', 'V1_orb_first_candle_no_cap', 'V2_min_stop_0.8pct', 'V3_no_vwap_rejection_short', 'V4_risk_1pct', 'V5_combo_V1_V2_V3']
def row(s, v):
    a, b = s['variants'][v]['cost5bp'], s['variants'][v]['cost10bp']
    pb = s['variants'][v].get('passBar', {})
    q = a.get('byQuarter', {}); pos = sum(1 for x in q.values() if x['expR'] > 0)
    return a, b, f"{pos}/{len(q)}", 'PASS' if pb.get('PASS') else 'fail'
def f(a, k='expR'): return '' if a.get(k) is None else f"{a[k]:+.3f}"
out = []
for win in ('test', 'dev'):
    for label, sip_tag in (('SIP, OR-RVOL (same spec as IEX)', f'{win}_cov85_or'), ('SIP, engine RVOL = max(premarket, OR)', f'{win}_cov85_engine')):
        pi = f'{R_IEX}/summary_{win}_cov85.json'; ps = f'{R_SIP}/summary_{sip_tag}.json'
        if not (os.path.exists(pi) and os.path.exists(ps)): continue
        si, ss = json.load(open(pi)), json.load(open(ps))
        out.append(f"\n### {win} window, IEX vs {label}\n")
        out.append("| Variant | IEX n | IEX exp R @0.05% | IEX CI | IEX exp R @0.10% | SIP n | SIP exp R @0.05% | SIP CI | SIP exp R @0.10% | SIP +qtrs | SIP pass |")
        out.append("|---|---:|---:|---|---:|---:|---:|---|---:|---|---|")
        for v in VN:
            ai, bi, qi, pi_ = row(si, v); as_, bs, qs, ps_ = row(ss, v)
            c1 = '' if not ai.get('ci95') else f"[{ai['ci95'][0]:+.3f}, {ai['ci95'][1]:+.3f}]"
            c2 = '' if not as_.get('ci95') else f"[{as_['ci95'][0]:+.3f}, {as_['ci95'][1]:+.3f}]"
            out.append(f"| {v} | {ai.get('n')} | {f(ai)} | {c1} | {f(bi)} | {as_.get('n')} | {f(as_)} | {c2} | {f(bs)} | {qs} | {ps_} |")
print('\n'.join(out))
