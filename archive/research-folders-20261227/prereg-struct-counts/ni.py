import pandas as pd, numpy as np, json
S=pd.read_pickle('fsds_sub.pkl'); N=pd.read_pickle('fsds_num.pkl')
S=S[S.form.isin(['10-K','10-Q','10-K/A','10-Q/A','20-F','40-F'])].copy()
S['cik']=S.cik.astype(int)
S['acc']=pd.to_datetime(S.accepted, errors='coerce')
S['per']=pd.to_datetime(S.period, format='%Y%m%d', errors='coerce')
N=N[N.tag=='CommonStockSharesOutstanding'].copy()
N['dd']=pd.to_datetime(N.ddate, format='%Y%m%d', errors='coerce')
N['v']=pd.to_numeric(N.value, errors='coerce')
N=N.merge(S[['adsh','cik','form','per','acc']], on='adsh')
N=N[(N.v>0)]
# keep cover-page-ish dates: ddate within 120 days after period end or before
N['gap']=(N.dd-N.per).dt.days
print(N.gap.describe())
# ticker mapping by date from form 4 submissions
F=pd.read_pickle('subs.pkl')
F['tk']=F.ISSUERTRADINGSYMBOL.str.upper().str.strip().str.replace('.','-')
F['cik']=pd.to_numeric(F.ISSUERCIK, errors='coerce')
F['fd']=pd.to_datetime(F.FILING_DATE, format='%d-%b-%Y')
F=F.dropna(subset=['tk','cik'])
# for each ticker, cik with most filings
tc=F.groupby(['tk','cik']).size().reset_index(name='n').sort_values('n').groupby('tk').tail(1)
t2c=dict(zip(tc.tk, tc.cik.astype(int)))
ct=json.load(open('company_tickers.json'))
for v in ct.values():
    t=v['ticker'].upper().replace('.','-')
    if t not in t2c: t2c[t]=int(v['cik_str'])
pd.to_pickle(t2c, 't2c.pkl')
H=pd.read_csv('/workspace/stock-trader/dojidad-count/sp500_hist.csv'); H['date']=pd.to_datetime(H.date); H=H.sort_values('date')
N=N.sort_values('acc')
# month ends
mes=pd.date_range('2015-12-31','2026-11-30', freq='ME')
rows=[]
detail=[]
for d in mes:
    j=np.searchsorted(H.date.values, np.datetime64(d), side='right')-1
    mem=[t.replace('.','-') for t in H.tickers.iloc[j].split(',')]
    ok=0; mapped=0
    for t in mem:
        c=t2c.get(t)
        if c is None: continue
        mapped+=1
        x=N[(N.cik==c)&(N.acc< d+pd.Timedelta(days=1))]
        if len(x)==0: continue
        # latest observation
        last=x.iloc[-1]
        # observation about 12 months earlier: ddate between 300 and 430 days before last.dd
        prev=x[(x.dd<=last.dd-pd.Timedelta(days=300))&(x.dd>=last.dd-pd.Timedelta(days=430))]
        if len(prev) and (d-last.acc).days<=200:
            ok+=1
    rows.append((d.strftime('%Y-%m-%d'), len(mem), mapped, ok))
R=pd.DataFrame(rows, columns=['date','members','mapped','with_ni'])
R['cov']=R.with_ni/R.members
R.to_csv('ni_coverage.csv', index=False)
R['year']=R.date.str[:4]
print(R.groupby('year').cov.mean().round(3).to_dict())
print(R.groupby('year').mapped.mean().round(1).to_dict())
