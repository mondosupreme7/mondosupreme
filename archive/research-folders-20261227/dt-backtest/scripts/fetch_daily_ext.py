"""Step 1: SIP daily bars (consolidated, Alpaca free tier historical) for every NYSE/NASDAQ/ARCA/AMEX/BATS symbol,
active and inactive (limits survivorship bias). Used ONLY for universe (price, 3-month ADV $), gaps, Rule 201, SPY 20-day.
Data only, no orders."""
import sys, json, os
sys.path.insert(0, os.path.dirname(__file__)); import alp
import pandas as pd
from concurrent.futures import ThreadPoolExecutor
a = json.load(open('/workspace/dt-backtest/data/assets.json'))
EX = {'NYSE', 'NASDAQ', 'ARCA', 'AMEX', 'BATS'}
import re
syms = sorted({x['symbol'] for x in a if x['exchange'] in EX and re.fullmatch(r'[A-Z]{1,5}', x['symbol'])})
print('symbols', len(syms), flush=True)
batches = [syms[i:i+100] for i in range(0, len(syms), 100)]
def run(i):
    b = batches[i]
    d = alp.bars_multi(b, '1Day', '2026-12-01T00:00:00Z', '2026-12-10T00:00:00Z', feed='sip', cache_key=f'daily_sip_ext_{i:04d}')
    rows = [(s, x['t'][:10], x['o'], x['h'], x['l'], x['c'], x['v']) for s, v in d.items() for x in v]
    return rows
rows = []
with ThreadPoolExecutor(3) as ex:
    for k, r in enumerate(ex.map(run, range(len(batches)))):
        rows.extend(r)
        if k % 20 == 0: print('batch', k, len(batches), len(rows), flush=True)
df = pd.DataFrame(rows, columns=['sym', 'date', 'o', 'h', 'l', 'c', 'v'])
df.to_pickle('/workspace/dt-backtest/data/daily_sip_ext.pkl')
print('done', len(df), df.sym.nunique())
