"""Fetch SIP daily bars 2015-06-01..2026-12-01 for all active+inactive US symbols (data only)."""
import sys, json, os, re
sys.path.insert(0, '/workspace/dt-backtest/scripts'); import alp
import pandas as pd
from concurrent.futures import ThreadPoolExecutor
alp.CACHE = '/workspace/pr389-guardrails/scratch/cache'; os.makedirs(alp.CACHE, exist_ok=True)
A = '/workspace/pr389-guardrails/scratch/assets.json'
if not os.path.exists(A):
    out = []
    for st in ('active', 'inactive'):
        out += alp.get('https://paper-api.alpaca.markets/v2/assets', dict(status=st, asset_class='us_equity'))
    json.dump(out, open(A, 'w'))
a = json.load(open(A))
EX = {'NYSE', 'NASDAQ', 'ARCA', 'AMEX', 'BATS'}
syms = sorted({x['symbol'] for x in a if x['exchange'] in EX and re.fullmatch(r'[A-Z]{1,5}', x['symbol'])})
print('symbols', len(syms), flush=True)
batches = [syms[i:i+100] for i in range(0, len(syms), 100)]
def run(i):
    d = alp.bars_multi(batches[i], '1Day', '2015-06-01T00:00:00Z', '2026-12-02T00:00:00Z', feed='sip', cache_key=f'daily_sip_long_{i:04d}')
    part = f'/workspace/pr389-guardrails/scratch/daily_parts/{i:04d}.pkl'
    if os.path.exists(part): return part
    pd.DataFrame([(s, x['t'][:10], x['o'], x['h'], x['l'], x['c'], x['v']) for s, v in d.items() for x in v],
                 columns=['sym', 'date', 'o', 'h', 'l', 'c', 'v']).to_pickle(part)
    return part
os.makedirs('/workspace/pr389-guardrails/scratch/daily_parts', exist_ok=True)
rows = []
with ThreadPoolExecutor(2) as ex:
    for k, r in enumerate(ex.map(run, range(len(batches)))):
        rows.append(r)
        if k % 20 == 0: print('batch', k, len(batches), len(rows), flush=True)
df = pd.concat([pd.read_pickle(x) for x in rows], ignore_index=True)
df.to_pickle('/workspace/pr389-guardrails/scratch/daily_sip_long.pkl')
print('done', len(df), df.sym.nunique(), df.date.min(), df.date.max(), flush=True)
