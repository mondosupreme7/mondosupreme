"""DEV-ONLY one-at-a-time parameter look (disclosed). Logs every config to dev_grid_log.txt."""
import s4lib as L, variants as Vr, json
G = {'V1_rsi2_stock_pullback': [dict(rsi_th=5), dict(rsi_th=15), dict(k=2.0), dict(k=4.0), dict(N=3), dict(N=8)],
     'V2_etf_3day_pullback': [dict(k=2.0), dict(k=4.0), dict(N=3), dict(N=8)],
     'V3_etf_donchian_trend': [dict(brk=20, exit_n=10), dict(brk=100, exit_n=50), dict(k=2.0), dict(k=4.0), dict(max_pos=10)],
     'V4_stock_52wk_high': [dict(vr_min=1.0), dict(vr_min=2.5), dict(exit_n=10), dict(exit_n=40), dict(k=2.0), dict(k=4.0)],
     'V5_event_gap_drift': [dict(gap_min=0.08), dict(vr_min=5.0), dict(N=10), dict(N=40), dict(k=2.0), dict(k=4.0)]}
out = open('dev_grid_log.txt', 'w')
for name, cfgs in G.items():
    for kw in cfgs:
        t5 = Vr.run(name, 'dev', 0.0005, **kw); t10 = Vr.run(name, 'dev', 0.0010, **kw)
        line = f"{name} {kw} n={len(t5)} exp5={t5.r.mean():+.3f} exp10={t10.r.mean():+.3f} win={100*(t5.r>0).mean():.0f}% hold={t5.hold.mean():.1f}"
        print(line); out.write(line + '\n'); out.flush()
