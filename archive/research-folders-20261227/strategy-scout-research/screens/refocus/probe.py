import sys, json
sys.path.insert(0, '/workspace/dt-backtest/scripts'); import alp
alp.CACHE='/workspace/strategy-scout-research/screens/refocus/cache'
syms=['TWTR','SIVB','ATVI','BBBY','FRC','JWN','WBA','PXD','SPLK','CTXS','ABMD','MCBC','TERN','MORF','CEB','NWLI','ONSM','ERF','FBMS']
d=alp.bars_multi(syms,'1Day','2016-01-01T00:00:00Z','2026-12-02T00:00:00Z',feed='sip',cache_key='probe_dead')
for s in syms:
    v=d.get(s) or []
    print(s, len(v), v[0]['t'][:10] if v else '', v[-1]['t'][:10] if v else '')
