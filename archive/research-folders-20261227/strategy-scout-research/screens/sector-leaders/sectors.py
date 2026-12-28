import json, datetime as dt
from zoneinfo import ZoneInfo
syms="SPY XLK XLF XLE XLV XLI XLY XLP XLU XLB XLRE XLC".split()
names=dict(XLK='Technology',XLF='Financials',XLE='Energy',XLV='Health Care',XLI='Industrials',XLY='Consumer Discretionary',XLP='Consumer Staples',XLU='Utilities',XLB='Materials',XLRE='Real Estate',XLC='Communication Services',SPY='S&P 500')
data={}
for s in syms:
    j=json.load(open(f'candidates/{s}.json'))['chart']['result'][0]
    ts=j['timestamp']; ac=j['indicators']['adjclose'][0]['adjclose']; c=j['indicators']['quote'][0]['close']
    rows=[(dt.datetime.fromtimestamp(t,ZoneInfo('America/New_York')).date(),a,cc) for t,a,cc in zip(ts,ac,c) if a is not None]
    data[s]=rows
spy=data['SPY']
print('dates last 5:',[r[0] for r in spy[-5:]])
n=len(spy); print('n',n)
out=[]
for s in syms:
    r=data[s]
    last=r[-1]
    def ret(k):
        return last[1]/r[-1-k][1]-1
    d30=ret(21); d63=ret(63)
    out.append((s,last[0],last[2],d30,d63,r[-22][0],r[-64][0]))
sp=[o for o in out if o[0]=='SPY'][0]
out.sort(key=lambda o:-o[3])
for o in out:
    print(o[0],names[o[0]],o[1],round(o[2],2),f'{o[3]*100:.2f}%',f'{(o[3]-sp[3])*100:+.2f}pp',f'{o[4]*100:.2f}%',f'{(o[4]-sp[4])*100:+.2f}pp', 'from',o[5],o[6])
