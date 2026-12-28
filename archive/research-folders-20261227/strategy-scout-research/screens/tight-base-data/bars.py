
import pandas as pd, sys
p=pd.read_csv('../data/prices_1y.csv',parse_dates=['date'])
p['date']=pd.to_datetime(p['date'].astype(str).str[:10])
for s in sys.argv[1:]:
    g=p[p.sym==s].set_index('date').sort_index().iloc[-45:]
    print('=====',s)
    print(g[['Open','High','Low','Close','Volume']].round(2).to_string())
