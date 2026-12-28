
import re, json, subprocess, sys, time
UA='Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36'
for f in sys.argv[1:]:
    h=subprocess.run(['curl','-sL','-A',UA,'https://finviz.com/screener.ashx?v=111&f='+f+'&r=1'],capture_output=True,text=True).stdout
    m=re.search(r'<script type="application/json" data-ssr-props[^>]*>(.*?)</script>',h,re.S)
    if not m: print(f,'blocked'); time.sleep(5); continue
    d=json.loads(m.group(1))
    rows=d['data']['rows']
    mc=[x['numbers'].get('marketCap') for x in rows]
    print(f, d['data']['totalCount'], 'mc range', min(x for x in mc if x) if any(mc) else None, max(x for x in mc if x) if any(mc) else None)
    time.sleep(2)
