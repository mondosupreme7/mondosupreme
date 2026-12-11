"""Study 4: fetch 2023 SIP daily bars (200-day / 252-day warm-up) for symbols ever liquid in 2024-26 plus the fixed ETF list.
Data only, no orders. Keys read inside alp.py, never printed."""
import sys, json
sys.path.insert(0,'/workspace/dt-backtest/scripts'); import alp
import pandas as pd
from concurrent.futures import ThreadPoolExecutor
ETF = json.load(open('/workspace/strategy-audit/paper-trading/practice/backtests/study4/etf_list.json'))
syms = sorted(set(json.load(open('/workspace/strategy-audit/paper-trading/practice/backtests/study4/warm_syms.json'))) | set(ETF))
batches = [syms[i:i+100] for i in range(0, len(syms), 100)]
def run(i):
    d = alp.bars_multi(batches[i], '1Day', '2023-01-01T00:00:00Z', '2024-01-02T00:00:00Z', feed='sip', cache_key=f'daily_sip_2023warm_{i:03d}')
    return [(s, x['t'][:10], x['o'], x['h'], x['l'], x['c'], x['v']) for s, v in d.items() for x in v]
rows = []
with ThreadPoolExecutor(3) as ex:
    for r in ex.map(run, range(len(batches))): rows += r
df = pd.DataFrame(rows, columns=['sym','date','o','h','l','c','v'])
df = df[df.date < '2024-01-02']
df.to_pickle('/workspace/strategy-audit/paper-trading/practice/backtests/study4/daily_sip_2023.pkl')
print('done', len(df), df.sym.nunique())
