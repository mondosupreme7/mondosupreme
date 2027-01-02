import pandas as pd, re
m=pd.read_parquet('/workspace/survfree-data/members.parquet')
m['date']=pd.to_datetime(m['date'])
f=pd.read_csv('/workspace/survfree-data/fja_intervals.csv')
f['start_date']=pd.to_datetime(f.start_date); f['end_date']=pd.to_datetime(f.end_date)
rows=[]
for y in range(2005,2016):
    d=m[(m.date>=f'{y}-06-01')&(m.date<=f'{y}-06-30')].date.max()
    for t in sorted(m[m.date==d].ticker):
        base=re.sub(r'-\d{6}$','',t)
        suf=re.search(r'-(\d{6})$',t)
        cands=f[f.ticker==base]
        name=None
        if len(cands):
            if suf:
                sd=pd.Timestamp(f'{suf.group(1)[:4]}-{suf.group(1)[4:]}-01')
                c2=cands[(cands.start_date<=sd+pd.Timedelta(days=62)) & (cands.end_date.isna() | (cands.end_date>=sd-pd.Timedelta(days=400)))]
                if len(c2): cands=c2
            else:
                c2=cands[(cands.start_date<=d) & (cands.end_date.isna() | (cands.end_date>=d))]
                if len(c2): cands=c2
            name=cands.iloc[-1].company
        rows.append((y,str(d.date()),t,base,name))
M=pd.DataFrame(rows,columns=['reb_year','reb_date','label','base','company'])
M.to_csv('data/members_dev.csv',index=False)
print(len(M), M.company.isna().sum())
print(M[M.company.isna()][['label']].drop_duplicates().T.to_string())
