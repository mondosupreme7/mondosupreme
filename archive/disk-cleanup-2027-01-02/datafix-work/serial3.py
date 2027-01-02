import sys
sys.argv = ['datafix_replay.py', '3']
src = open('datafix_replay.py').read().replace("open('datafix_replay.json', 'w')", "open('serial_3.json', 'w')")
exec(compile(src, 'datafix_replay.py', 'exec'), {'__name__': '__main__'})
