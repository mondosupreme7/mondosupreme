import cProfile, pstats, io, sys
sys.argv = ['datafix_replay.py', '3']
src = open('datafix_replay.py').read().replace("for label, adj in (('before_adjustment_all', 'all'), ('after_adjustment_split', 'split')):", "for label, adj in (('before_adjustment_all', 'all'),):").replace("runs['after_adjustment_split']['trades']", "runs['before_adjustment_all']['trades']")
import time
T0 = time.time()
pr = cProfile.Profile(); pr.enable()
exec(compile(src, 'datafix_replay.py', 'exec'), {'__name__': '__main__'})
pr.disable()
print("elapsed", round(time.time() - T0))
s = io.StringIO(); pstats.Stats(pr, stream=s).sort_stats('cumulative').print_stats(25); print(s.getvalue())
