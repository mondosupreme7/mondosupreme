
import pandas as pd, numpy as np
df=pd.read_csv('scan_all.csv'); df=df[df.adv50>1e6]
p=pd.read_csv('../data/prices_1y.csv',parse_dates=['date']); p['date']=pd.to_datetime(p['date'].astype(str).str[:10])
res=[]
for _,r in df.iterrows():
    g=p[p.sym==r.sym].set_index('date').sort_index()
    hl=((g.High-g.Low)/g.Close)
    adr15=hl.iloc[-16:-1].mean()*100  # full sessions
    pinned = adr15 < 1.0
    # base: for windows 10..25, require width<10
    opts=[]
    for N in range(10,26):
        w=r[f'w{N}_width']; b=r[f'w{N}_below']
        if w<0.10: opts.append((N,w,b))
    if not opts: 
        # near miss: check min width
        ws=min(r[f'w{N}_width'] for N in range(10,26))
        res.append(dict(sym=r.sym,status='no-tight',minw=round(ws*100,1),adr15=round(adr15,2),r3m=round(r.r3m*100,1)))
        continue
    # prefer longest window whose width<10 and below<=3%; else longest with width<10
    near=[o for o in opts if o[2]<=0.03]
    pick = max(near) if near else max(opts)
    N=pick[0]
    # is the base start meaningful? extend check: window N+? 
    res.append(dict(sym=r.sym,company=r.company,sector=r.sector,country=r.country,mcap=round(r.mcap/1000,1),price=round(r.price,2),r3m=round(r.r3m*100,1),
        status='pinned' if pinned else 'cand', adr15=round(adr15,2), N=N, start=r[f'w{N}_start'], H=round(r[f'w{N}_H'],2), Hd=r[f'w{N}_Hdate'], L=round(r[f'w{N}_L'],2), Ld=r[f'w{N}_Ldate'],
        width=round(pick[1]*100,1), below=round(pick[2]*100,1), drift=round(r[f'w{N}_drift']*100,1), volr=round(r[f'w{N}_volratio'],2), v2v1=round(r[f'w{N}_vol2v1'],2),
        longest_ok=max(o[0] for o in opts), sma20=round(r.sma20,2), sma50=round(r.sma50,2), sma200=round(r.sma200,2), rs1m=round(r.rs1m*100,1), rs3m=round(r.rs3m*100,1), hi52=round(r.hi52,2)))
t=pd.DataFrame(res)
t.to_csv('cands.csv',index=False)
pd.set_option('display.width',300); pd.set_option('display.max_rows',300); pd.set_option('display.max_colwidth',30)
c=t[t.status!='no-tight']
print(c.sort_values(['status','width']).to_string())
print('no-tight count', (t.status=='no-tight').sum())
