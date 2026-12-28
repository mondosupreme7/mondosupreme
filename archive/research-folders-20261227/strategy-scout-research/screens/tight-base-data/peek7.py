
import runpy, sys
sys.argv=['fv_scrape2.py','141','cap_2to50,sh_avgvol_o1000','fv_perf.json']
try:
    runpy.run_path('fv_scrape2.py', run_name='__main__')
except Exception as e:
    import traceback; traceback.print_exc()
