import pandas as pd, numpy as np, urllib.request, time, re, html
M=pd.read_csv('data/cov_final.csv')
K=pd.read_csv('data/pre2009_10k_index.csv',parse_dates=['filed'])
K['path']=K.path.str.extract(r'(edgar/\S+)')[0]
K=K[K.form.isin(['10-K','10-K405','20-F','40-F'])]
UA={'User-Agent':'mondosupreme-research research@mondosupreme.com'}
out=[]
for y in [2005,2006,2007,2008,2009]:
    s=M[M.reb_year==y]
    pick=s.sample(8,random_state=y)
    for _,r in pick.iterrows():
        d=pd.Timestamp(r.reb_date)
        cands=set()
        for col in ['nc','tc']:
            try: cands|=set(int(x) for x in eval(r[col]))
            except: pass
        for c in [r.cik,r.cik2]:
            if pd.notna(c): cands.add(int(c))
        kk=K[K.cik.isin(cands)&(K.filed<d)&(K.filed>=d-pd.Timedelta(days=550))].sort_values('filed')
        if not len(kk):
            out.append(dict(y=y,label=r.label,status='no filing')); continue
        f=kk.iloc[-1]
        url='https://www.sec.gov/Archives/'+f.path
        try:
            t=urllib.request.urlopen(urllib.request.Request(url,headers=UA),timeout=90).read().decode('latin-1')
        except Exception as e:
            out.append(dict(y=y,label=r.label,status='err '+str(e)[:40])); continue
        time.sleep(0.15)
        txt=html.unescape(re.sub(r'<[^>]+>',' ',t))
        txt=re.sub(r'\s+',' ',txt)
        rd=bool(re.search(r'research (and|&) development|research, development',txt,re.I))
        rev=bool(re.search(r'total revenues?|net revenues?|net sales|revenues',txt,re.I))
        out.append(dict(y=y,label=r.label,cik=f.cik,form=f.form,filed=str(f.filed.date()),rd_mention=rd,rev_mention=rev,bytes=len(t),status='ok'))
O=pd.DataFrame(out)
print(O.to_string())
O.to_csv('data/sample_parse.csv',index=False)
