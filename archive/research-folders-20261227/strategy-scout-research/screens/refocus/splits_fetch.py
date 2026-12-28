import sys, json
sys.path.insert(0, '/workspace/dt-backtest/scripts'); import alp
out=[]; tok=None
while True:
    p=dict(types='forward_split,reverse_split', start='2015-06-01', end='2026-12-26', limit=1000)
    if tok: p['page_token']=tok
    o=alp.get('https://data.alpaca.markets/v1/corporate-actions', p)
    ca=o['corporate_actions']
    for k,v in ca.items():
        for x in v:
            x['kind']=k; out.append(x)
    tok=o.get('next_page_token')
    if not tok: break
json.dump(out, open('splits_all.json','w'))
from collections import Counter
print(len(out), Counter(x['kind'] for x in out))
