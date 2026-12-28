
import pandas as pd, numpy as np
p=pd.read_csv('../data/prices_1y.csv',parse_dates=['date'])
p['date']=pd.to_datetime(p['date'].astype(str).str[:10])
u=pd.read_csv('universe_2to50.csv'); u['sym']=u.ticker.str.replace('.','-',regex=False)
D24=pd.Timestamp('2026-12-24'); D23=pd.Timestamp('2026-12-23')
spy=p[p.sym=='SPY'].set_index('date').sort_index()['Close']
spy1=spy.iloc[-1]/spy.iloc[-22]-1; spy3=spy.iloc[-1]/spy.iloc[-64]-1
print('SPY last', spy.index[-1].date(), round(spy.iloc[-1],2), '1M base', spy.index[-22].date(), round(spy.iloc[-22],2), round(spy1*100,2), '3M base', spy.index[-64].date(), round(spy.iloc[-64],2), round(spy3*100,2))
out=[]; missing=[]
for _,ur in u.iterrows():
    g=p[p.sym==ur.sym].set_index('date').sort_index()
    if g.empty or g.index[-1]!=D24 or len(g)<200: missing.append(ur.sym); continue
    c=g['Close']; h=g['High']; l=g['Low']; v=g['Volume']
    last=c.iloc[-1]
    s3=c.iloc[-64]; d3=c.index[-64]
    r3=last/s3-1
    if r3<0.20: continue
    adv50=v[v.index<=D23].iloc[-50:].mean()
    rec=dict(sym=ur.sym,company=ur.company,sector=ur.sector,industry=ur.industry,country=ur.country,mcap=ur.mcap,fv_avgvol=ur.avgvol,
             price=last,close23=c.loc[D23],p3m_start=s3,d3m_start=d3.date(),r3m=r3,adv50=adv50,
             sma20=c.iloc[-20:].mean(),sma50=c.iloc[-50:].mean(),sma200=c.iloc[-200:].mean(),
             r1m=last/c.iloc[-22]-1, rs1m=(last/c.iloc[-22]-1)-spy1, rs3m=r3-spy3,
             hi52=h.iloc[-252:].max(), hi52_date=h.iloc[-252:].idxmax().date())
    # windows
    best=None
    for N in range(10,26):
        w=g.iloc[-N:]
        H=w.High.max(); L=w.Low.min()
        width=(H-L)/L
        below=(H-last)/H
        # prior leg volume: 20 sessions before window
        pre=v.iloc[-N-20:-N].mean()
        bv=v.iloc[-N:-1].mean()  # exclude half day
        # half split
        half=N//2
        v1=v.iloc[-N:-N+half].mean(); v2=v.iloc[-N+half:-1].mean()
        # closes range
        cw=(w.Close.max()-w.Close.min())/w.Close.min()
        # drift: slope of closes
        x=np.arange(N); slope=np.polyfit(x,w.Close.values,1)[0]*N/w.Close.mean()
        d=dict(N=N,start=w.index[0].date(),H=H,Hdate=w.High.idxmax().date(),L=L,Ldate=w.Low.idxmin().date(),width=width,below=below,cw=cw,drift=slope,volratio=bv/pre if pre else np.nan,vol2v1=v2/v1 if v1 else np.nan,basevol=bv,prevol=pre)
        rec.update({f'w{N}_'+k:val for k,val in d.items() if k!='N'})
    out.append(rec)
df=pd.DataFrame(out)
df.to_csv('scan_all.csv',index=False)
print('missing',len(missing),missing[:20])
print('3m>=20% and adv? ',len(df), 'adv50>1M', (df.adv50>1e6).sum())
