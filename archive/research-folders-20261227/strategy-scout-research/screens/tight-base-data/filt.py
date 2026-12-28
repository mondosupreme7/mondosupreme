
import pandas as pd, numpy as np
df=pd.read_csv('scan_all.csv')
df=df[df.adv50>1e6]
rows=[]
for _,r in df.iterrows():
    ok=[]
    for N in range(10,26):
        if r[f'w{N}_width']<0.10: ok.append(N)
    best=None
    # choose the longest window with width<10%, and report near-top
    if ok:
        N=max(ok)
        best=N
    # also the tightest
    rec=dict(sym=r.sym,company=r.company,sector=r.sector,country=r.country,mcap=round(r.mcap/1000,1),price=round(r.price,2),r3m=round(r.r3m*100,1),adv50=round(r.adv50/1e6,2),
             n_ok=len(ok), okN=(min(ok),max(ok)) if ok else None)
    for N in [10,15,20,25]:
        rec[f'w{N}']=round(r[f'w{N}_width']*100,1)
        rec[f'b{N}']=round(r[f'w{N}_below']*100,1)
    if best:
        rec['bestN']=best; rec['bw']=round(r[f'w{best}_width']*100,1); rec['bbelow']=round(r[f'w{best}_below']*100,1); rec['drift']=round(r[f'w{best}_drift']*100,1)
    # min width across windows and its below
    ws={N:r[f'w{N}_width'] for N in range(10,26)}
    Nm=min(ws,key=ws.get); rec['minN']=Nm; rec['minw']=round(ws[Nm]*100,1); rec['minbelow']=round(r[f'w{Nm}_below']*100,1)
    rows.append(rec)
t=pd.DataFrame(rows)
pd.set_option('display.width',250); pd.set_option('display.max_rows',300); pd.set_option('display.max_colwidth',28)
print(t.sort_values('minw').to_string())
t.to_csv('filt.csv',index=False)
