
import pandas as pd
m=pd.read_csv('missing_prices.csv',parse_dates=['date']); m['date']=pd.to_datetime(m['date'].astype(str).str[:10])
p=pd.read_csv('../data/prices_1y.csv',parse_dates=['date']); p['date']=pd.to_datetime(p['date'].astype(str).str[:10])
for s,g in m.groupby('sym'):
    g=g.set_index('date').sort_index()
    if len(g)<64: print(s,'short',len(g)); continue
    c=g.Close; r3=c.iloc[-1]/c.iloc[-64]-1
    adv=g.Volume.iloc[-51:-1].mean()
    ws=[]
    for N in range(10,26):
        w=g.iloc[-N:]; ws.append((w.High.max()-w.Low.min())/w.Low.min())
    print(s, g.index[-1].date(), 'last',round(c.iloc[-1],2),'r3m %.1f'%(r3*100),'adv %.2fM'%(adv/1e6),'minwidth %.1f'%(min(ws)*100), 'w10 %.1f w15 %.1f w20 %.1f w25 %.1f'%tuple(ws[i]*100 for i in [0,5,10,15]))
# IPOs with >=64 sessions
u=pd.read_csv('universe_2to50.csv'); u['sym']=u.ticker.str.replace('.','-',regex=False)
for s in ['AVEX','CSQR','DPC','FRVO','HAWK','LFTO','MBGL','OCTV','PBLS','XE','ARXS','BSP','CBRS','FDXF','INIO','JAN','MAIR','QNT','WSE','ACCV','VYLR']:
    g=p[p.sym==s].set_index('date').sort_index()
    if len(g)<64: print(s,'short',len(g)); continue
    c=g.Close; r3=c.iloc[-1]/c.iloc[-64]-1
    ws=[]
    for N in range(10,26):
        w=g.iloc[-N:]; ws.append(((w.High.max()-w.Low.min())/w.Low.min(), (w.High.max()-c.iloc[-1])/w.High.max()))
    mn=min(ws)
    print(s,'len',len(g),'r3m %.1f'%(r3*100),'minwidth %.1f below %.1f'%(mn[0]*100,mn[1]*100))
