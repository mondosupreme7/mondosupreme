
import pandas as pd, numpy as np
p=pd.read_csv('../data/prices_1y.csv',parse_dates=['date']); p['date']=pd.to_datetime(p['date'].astype(str).str[:10])
rf=pd.read_csv('refresh_close.csv',parse_dates=['date'])
miss=pd.read_csv('missing_prices.csv',parse_dates=['date']); miss['date']=pd.to_datetime(miss['date'].astype(str).str[:10])
p=pd.concat([p[~p.sym.isin(miss.sym.unique()) | (p.sym=='SPY')], miss[miss.sym!='SPY']],ignore_index=True)
# replace Dec 24 rows with refreshed closes
key=rf[rf.date==pd.Timestamp('2026-12-24')].set_index('sym')
for s,r in key.iterrows():
    m=(p.sym==s)&(p.date==pd.Timestamp('2026-12-24'))
    if m.sum()==0:
        print('no dec24 row for',s); continue
    for col in ['Open','High','Low','Close','Volume']:
        p.loc[m,col]=r[col]
p.to_csv('prices_final.csv',index=False)
spy=p[p.sym=='SPY'].set_index('date').sort_index().Close
spy1=spy.iloc[-1]/spy.iloc[-22]-1; spy3=spy.iloc[-1]/spy.iloc[-64]-1
print('SPY close', round(spy.iloc[-1],2), '1m base', spy.index[-22].date(), round(spy.iloc[-22],2), '%.2f%%'%(spy1*100), '3m base', spy.index[-64].date(), round(spy.iloc[-64],2), '%.2f%%'%(spy3*100))
bases={'WMG':'2026-11-20','YUMC':'2026-11-25','JAN':'2026-12-03','HTHT':'2026-11-19','YUM':'2026-11-24','PFGC':'2026-11-19','VRDN':'2026-12-02','SNN':'2026-11-19','TSN':'2026-11-23','VLTO':'2026-12-08','EIX':'2026-11-19','ROL':'2026-11-19','OUT':'2026-12-08','ALC':'2026-12-10','VRSK':'2026-11-24','CART':'2026-11-19','MBGL':'2026-12-02','JAN4':'2026-11-27'}
out=[]
for k,sd in bases.items():
    s='JAN' if k=='JAN4' else k
    g=p[p.sym==s].set_index('date').sort_index(); c=g.Close; last=c.iloc[-1]
    w=g[g.index>=pd.Timestamp(sd)]; H=w.High.max(); L=w.Low.min(); N=len(w)
    basev=w.Volume.iloc[:-1].mean(); pre=g[g.index<pd.Timestamp(sd)].Volume.iloc[-20:].mean()
    half=N//2; v1=w.Volume.iloc[:half].mean(); v2=w.Volume.iloc[half:-1].mean()
    sma20=c.iloc[-20:].mean(); sma50=c.iloc[-50:].mean()
    sma200=c.iloc[-200:].mean() if len(c)>=200 else np.nan
    r1=last/c.iloc[-22]-1; r3=last/c.iloc[-64]-1
    hi52=g.High.iloc[-252:].max()
    x=np.arange(N); sl=np.polyfit(x,w.Close.values,1)[0]*N/w.Close.mean()*100
    d=dict(sym=k,close=round(last,2),c23=round(c.iloc[-2],2),d3=c.index[-64].date(),p3=round(c.iloc[-64],2),r3=round(r3*100,1),
      start=sd,N=N,H=round(H,2),Hd=w.High.idxmax().date(),L=round(L,2),Ld=w.Low.idxmin().date(),width=round((H-L)/L*100,1),widthH=round((H-L)/H*100,1),below=round((H-last)/H*100,1),
      sma20=round(sma20,2),sma50=round(sma50,2),sma200=round(sma200,2) if sma200==sma200 else None,
      r1=round(r1*100,1),rs1=round((r1-spy1)*100,1),rs3=round((r3-spy3)*100,1),hi52=round(hi52,2),hi52d=g.High.iloc[-252:].idxmax().date(),
      basev=round(basev/1e6,2),prevol=round(pre/1e6,2),volr=round(basev/pre,2),v2v1=round(v2/v1,2),adv50=round(g.Volume.iloc[-51:-1].mean()/1e6,2),slope=round(sl,1),
      v24=round(g.Volume.iloc[-1]/1e6,2), maxclose=round(w.Close.max(),2))
    out.append(d)
o=pd.DataFrame(out); o.to_csv('final_metrics.csv',index=False)
pd.set_option('display.width',300); pd.set_option('display.max_columns',50)
print(o.T.to_string())
