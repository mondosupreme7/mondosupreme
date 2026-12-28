import pandas as pd, numpy as np
p=pd.read_csv('prices_2y.csv'); p['date']=pd.to_datetime(p['date'].astype(str).str[:10])
fv=pd.read_csv('fv111.csv')
meta=fv.set_index('ticker')
rows=[]
for sym,g in p.groupby('sym'):
    g=g.sort_values('date').reset_index(drop=True)
    if len(g)<230: continue
    c=g.Close; h=g.High; v=g.Volume
    s20=c.rolling(20).mean(); s50=c.rolling(50).mean(); s200=c.rolling(200).mean()
    i=len(g)-1
    last=c[i]
    # recent high: max high in last 11 sessions (incl today) ~ 2 weeks
    w=g.iloc[i-10:i+1]
    hi_idx=w.High.idxmax(); hi=g.High[hi_idx]
    off=last/hi-1
    # 20d high for context
    hi20=g.High.iloc[i-19:i+1].max()
    av20=v.iloc[i-20:i].mean()  # prior 20 sessions excl today
    av50=v.iloc[i-50:i].mean()
    av20f=v.iloc[i-21:i-1].mean() # 20 sessions ending Dec 23
    # pullback days: sessions after the high
    pb=g.iloc[hi_idx+1:i+1]
    pb_full=pb[pb.date<pd.Timestamp('2026-12-24')]
    pbv=pb_full.Volume.mean() if len(pb_full) else np.nan
    upv=g.iloc[max(0,hi_idx-9):hi_idx+1].Volume.mean()
    rows.append(dict(sym=sym,date=g.date[i].date(),close=last,sma20=s20[i],sma50=s50[i],sma200=s200[i],
      sma50_10ago=s50[i-10],sma200_20ago=s200[i-20],sma50_20ago=s50[i-20],sma20_5ago=s20[i-5],
      hi=hi,hi_date=g.date[hi_idx].date(),off=off,hi20=hi20,off20=last/hi20-1,
      av20=av20,av50=av50,av20f=av20f,pb_days=len(pb),pb_full_days=len(pb_full),pbv=pbv,upv=upv,
      vol_today=v[i],vol_prev=v[i-1],
      ret21=last/c[i-21]-1, ret63=last/c[i-63]-1,
      hi52=h.iloc[max(0,i-251):i+1].max()))
d=pd.DataFrame(rows)
spy=d[d.sym=='SPY'].iloc[0]
d['rs1m']=d.ret21-spy.ret21; d['rs3m']=d.ret63-spy.ret63
d=d.merge(fv[['ticker','company','sector','industry','country','marketCap']],left_on='sym',right_on='ticker',how='left')
d.to_csv('metrics_all.csv',index=False)
print('SPY',spy.close,spy.ret21,spy.ret63)
m=d[d.ticker.notna()].copy()
print('in fv',len(m))
m['stage2']=(m.close>m.sma50)&(m.close>m.sma200)&(m.sma50>m.sma50_10ago)&(m.sma200>m.sma200_20ago)
print('stage2',m.stage2.sum())
m['pb']=(m.off<=-0.05)&(m.off>=-0.12)&(m.pb_days>=2)
print('stage2+pb',(m.stage2&m.pb).sum())
c=m[m.stage2&m.pb].copy()
c['pbv_av20']=c.pbv/c.av20f; c['pbv_av50']=c.pbv/c.av50
pd.set_option('display.width',250); pd.set_option('display.max_rows',200)
print(c.sort_values('off')[['sym','sector','industry','country','marketCap','close','sma50','sma200','hi','hi_date','off','pb_days','pbv_av20','pbv_av50','rs1m','rs3m']].round(3).to_string())
