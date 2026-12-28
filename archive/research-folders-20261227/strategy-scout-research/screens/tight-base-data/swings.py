
import pandas as pd
p=pd.read_csv('prices_final.csv',parse_dates=['date'])
b={'YUMC':'2026-11-25','TSN':'2026-11-23','YUM':'2026-11-24','WMG':'2026-11-20','JAN':'2026-12-03','HTHT':'2026-11-19','VRDN':'2026-12-02','SNN':'2026-11-19'}
for s,sd in b.items():
    g=p[p.sym==s].set_index('date').sort_index()
    w=g[g.index>=pd.Timestamp(sd)]
    lows=[(str(w.index[i].date()),round(w.Low.iloc[i],2)) for i in range(1,len(w)-1) if w.Low.iloc[i]<=w.Low.iloc[i-1] and w.Low.iloc[i]<=w.Low.iloc[i+1]]
    highs=[(str(w.index[i].date()),round(w.High.iloc[i],2)) for i in range(1,len(w)-1) if w.High.iloc[i]>=w.High.iloc[i-1] and w.High.iloc[i]>=w.High.iloc[i+1]]
    print(s,'swing lows',lows,'| swing highs',highs)
    pre=g[(g.index<pd.Timestamp(sd))]
    print('   pre-base 15 sessions: low', round(pre.Low.iloc[-15:].min(),2), 'on', pre.Low.iloc[-15:].idxmin().date(), '| 3m window low', round(g.Low.iloc[-64:].min(),2), 'on', g.Low.iloc[-64:].idxmin().date())
