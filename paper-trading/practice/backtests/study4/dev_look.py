import sys, json, time, numpy as np, pandas as pd
import s4lib as L, variants as Vr
for name in Vr.VARS:
    t0 = time.time(); t5 = Vr.run(name, 'dev', 0.0005); t10 = Vr.run(name, 'dev', 0.0010)
    if len(t5) == 0: print(name, 'NO TRADES'); continue
    print(name, 'n', len(t5), 'exp5 %.3f' % t5.r.mean(), 'exp10 %.3f' % t10.r.mean(), 'win %.1f' % (100 * (t5.r > 0).mean()), 'hold %.1f' % t5.hold.mean(), dict(t5.exitReason.value_counts()), '%.0fs' % (time.time() - t0))
