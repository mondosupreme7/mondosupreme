"""Record the official picks (symbol, session) per adjustment by wrapping scan.official_picks; replay logic unchanged."""
import json, pickle, sys
sys.argv = ['x', '250', '2026-12-03', '6']
import importlib.util
spec = importlib.util.spec_from_file_location('fr', 'fast_replay.py')
src = open('fast_replay.py').read().split("if __name__ == '__main__':")[0]
g = {}; exec(compile(src, 'fast_replay.py', 'exec'), g)
rp = g['rp']; scan = g['scan']
Y = g['yahoo_cached'](); earn, _ = g['earnings_cached'](Y)
out = {}
for label, adj in (('before', 'all'), ('after', 'split')):
    merged, _ = g['merged_cached'](adj, Y)
    spy = merged.pop('SPY', [])
    log = []
    orig = scan.official_picks
    def wrapped(rows, market=None, _o=orig, _log=log):
        res = _o(rows, market)
        _log.append([r.get('symbol') for r in res])
        return res
    scan.official_picks = wrapped
    r = rp.replay_sessions(g['sessions'], merged, earn, {}, spy)
    scan.official_picks = orig
    assert len(log) == len(r['perSession']), (len(log), len(r['perSession']))
    picks = sorted([[s, ps['date']] for ps, syms in zip(r['perSession'], log) for s in syms])
    out[label] = dict(picks=picks, official=r['official'], trades=r['trades'])
    print(label, len(picks), r['official'], flush=True)
b = {tuple(x) for x in out['before']['picks']}; a = {tuple(x) for x in out['after']['picks']}
out['droppedPicks'] = sorted(map(list, b - a)); out['addedPicks'] = sorted(map(list, a - b))
json.dump(out, open('official_picks_250.json', 'w'), indent=1)
print('dropped', out['droppedPicks']); print('added', out['addedPicks'])
