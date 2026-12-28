import sys, json
sys.path.insert(0, '/workspace/dt-backtest/scripts'); import alp
o=alp.get('https://data.alpaca.markets/v1/corporate-actions', dict(types='forward_split', start='2016-01-01', end='2016-03-31', limit=1000))
print(type(o), list(o)[:5] if isinstance(o, dict) else len(o))
ca=o.get('corporate_actions', o)
if isinstance(ca, dict):
    for k,v in ca.items():
        print(k, len(v)); print(str(v[:2])[:600])
print('next', o.get('next_page_token'))
