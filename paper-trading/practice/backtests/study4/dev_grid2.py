"""DEV-ONLY second look at V3 (n too small in first grid). Logged to dev_grid_log.txt (append)."""
import s4lib as L, variants as Vr
out = open('dev_grid_log.txt', 'a')
for kw in [dict(brk=20, exit_n=10, max_pos=10), dict(brk=55, exit_n=20, max_pos=10, max_new=5), dict(brk=40, exit_n=15, max_pos=10), dict(brk=20, exit_n=10, max_pos=10, k=2.0), dict(brk=20, exit_n=10, max_pos=10, k=4.0)]:
    t5 = Vr.run('V3_etf_donchian_trend', 'dev', 0.0005, **kw); t10 = Vr.run('V3_etf_donchian_trend', 'dev', 0.0010, **kw)
    line = f"V3_etf_donchian_trend {kw} n={len(t5)} exp5={t5.r.mean():+.3f} exp10={t10.r.mean():+.3f} win={100*(t5.r>0).mean():.0f}% hold={t5.hold.mean():.1f}"
    print(line); out.write(line + '\n')
