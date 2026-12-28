
import numpy as np, pandas as pd, time, sys
t0=time.time()
d='/workspace/strategy-scout-research/screens/event1227/'
df=pd.read_parquet(d+'panel_lean.parquet', columns=['ep','date','a_open','a_close','ret1','elig5','elig1','c_10k','c_200'])
df=df.sort_values(['ep','date']).reset_index(drop=True)
gb=df.groupby('ep',sort=False)
o1=gb['a_open'].shift(-1); c1=gb['a_close'].shift(-1); c3=gb['a_close'].shift(-3); c5=gb['a_close'].shift(-5)
p_ac=df['a_close']/(1+df['ret1'])
df['oc0']=df['a_close']/df['a_open']-1      # intraday move on signal day
df['gap0']=df['a_open']/p_ac-1
R={'co1':o1/df['a_close']-1,'cc1':c1/df['a_close']-1,'cc3':c3/df['a_close']-1,'cc5':c5/df['a_close']-1}
for k,v in R.items(): df[k]=v.astype(np.float32)
df['year']=pd.DatetimeIndex(df['date']).year
out=[]
for el in ['elig5','elig1']:
    base=df[df[el] & (df['ret1'].abs()<=0.6)]
    ctrl={k: base.groupby('date')[k].mean() for k in R}
    sigs={
     'cc<=-8%':base['ret1']<=-0.08,
     'cc<=-10%':base['ret1']<=-0.10,
     'cc<=-15%':base['ret1']<=-0.15,
     'intraday oc<=-8% & gap>-2%':(base['oc0']<=-0.08)&(base['gap0']>-0.02),
     'intraday oc<=-10%':(base['oc0']<=-0.10),
     'bottom1% ret1 daily':base['ret1']<=base.groupby('date')['ret1'].transform(lambda s:s.quantile(0.01)),
    }
    for sn,m in sigs.items():
        ev=base[m]
        for k in R:
            e=ev[['date','year',k,'c_10k']].dropna()
            x=e[k]-e['date'].map(ctrl[k])
            for win,mask in [('dev',e['year']<=2020),('dev_ex2020',e['year']<=2019),('test',e['year']>=2021)]:
                xs=x[mask].dropna(); 
                if len(xs)<20: continue
                q=xs.quantile(0.99); tr=xs[xs<=q]
                dm=xs.groupby(e.loc[xs.index,'date']).mean()
                t=dm.mean()/dm.std()*np.sqrt(len(dm)) if len(dm)>2 else np.nan
                cost=2*e.loc[xs.index,'c_10k'].mean()
                out.append(dict(univ=el,sig=sn,hold=k,win=win,n=len(xs),ndates=len(dm),mean=xs.mean()*100,trim1=tr.mean()*100,med=xs.median()*100,t_day=t,rt_cost=cost*100,net=(xs.mean()-cost)*100,mde_ir=2.8/np.sqrt(len(dm))))
        out.append(dict(univ=el,sig=sn,hold='COUNT16+',win='all',n=int(m.sum())))
r=pd.DataFrame(out)
r.to_csv('/workspace/strategy-scout-research/screens/area6c2_bigdecline_overnight.csv',index=False)
pd.set_option('display.width',250); pd.set_option('display.max_rows',500)
print(r[(r.univ=='elig5')&(r.win!='dev_ex2020')].round(3).to_string(index=False))
print(r[(r.univ=='elig1')&(r.win=='dev')].round(3).to_string(index=False))
print('secs',time.time()-t0)
