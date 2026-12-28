
import pandas as pd, numpy as np, sys
p=pd.read_csv('../data/prices_1y.csv',parse_dates=['date']); p['date']=pd.to_datetime(p['date'].astype(str).str[:10])
for arg in sys.argv[1:]:
    s,sd=arg.split(':')
    g=p[p.sym==s].set_index('date').sort_index()
    w=g[g.index>=pd.Timestamp(sd)]
    c=w.Close.values; n=len(c)
    x=np.arange(n); sl=np.polyfit(x,c,1)[0]
    r2=np.corrcoef(x,c)[0,1]**2
    net=(c[-1]/c[0]-1)*100
    atr=(w.High-w.Low).mean()/w.Close.mean()*100
    # position in range
    H=w.High.max(); L=w.Low.min()
    pos=(w.Close.iloc[-1]-L)/(H-L)*100
    # closes above midpoint share in last 5 sessions
    print(f"{s} from {sd}: n={n} net close change {net:+.1f}% | slope over window {sl*n/c.mean()*100:+.1f}% R2 {r2:.2f} | avg daily range {atr:.1f}% | close position in range {pos:.0f}% | last5 closes: " + ' '.join(f'{v:.2f}' for v in c[-5:]))
