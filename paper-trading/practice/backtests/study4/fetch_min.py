"""Study 4 V6: 1-minute IEX bars for SPY/QQQ/IWM, 2024-06-01..2026-12-01. Data only."""
import sys, json
sys.path.insert(0,'/workspace/dt-backtest/scripts'); import alp
import pandas as pd
rows=[]
for s in ['SPY','QQQ','IWM']:
    for (a,b) in [('2024-06-01','2025-01-01'),('2025-01-01','2025-07-01'),('2025-07-01','2026-01-01'),('2026-01-01','2026-12-02')]:
        d = alp.bars_multi([s],'1Min',a+'T00:00:00Z',b+'T00:00:00Z',feed='iex',cache_key=f'min_iex_{s}_{a}')
        rows += [(s,x['t'],x['o'],x['h'],x['l'],x['c'],x['v']) for x in d.get(s,[])]
        print(s,a,len(rows),flush=True)
df=pd.DataFrame(rows,columns=['sym','t','o','h','l','c','v']); df.to_pickle('min_iex_3etf.pkl'); print('done',len(df))
