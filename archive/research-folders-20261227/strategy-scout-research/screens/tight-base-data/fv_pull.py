
import re, json, subprocess, sys, time, os
UA='Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36'
view, filt, out = sys.argv[1], sys.argv[2], sys.argv[3]
order = sys.argv[4] if len(sys.argv)>4 else ''
delay = float(sys.argv[5]) if len(sys.argv)>5 else 1.5
store = json.load(open(out)) if os.path.exists(out) else {'rows':{}}
def get(url):
    return subprocess.run(['curl','-sL','-A',UA,url],capture_output=True,text=True).stdout
r=1; tot=None; fails=0
while True:
    if str(r) in store['rows']:
        if tot is not None and r+20>tot: break
        r+=20
        if tot is None and len(store['rows'])>0 and str(r) not in store['rows']:
            pass
        continue
    url=f'https://finviz.com/screener.ashx?v={view}&f={filt}&r={r}'+(f'&o={order}' if order else '')
    h=get(url)
    m=re.search(r'<script type="application/json" data-ssr-props[^>]*>(.*?)</script>',h,re.S)
    if not m:
        fails+=1; print('blocked at',r,'fails',fails,flush=True)
        if fails>=3: break
        time.sleep(60); continue
    d=json.loads(m.group(1))['data']
    store['rows'][str(r)]=d['rows']; tot=d['totalCount']; store['total']=tot
    json.dump(store,open(out,'w'))
    print('got',r,'/',tot,flush=True)
    if r+20>tot: break
    r+=20; time.sleep(delay)
print('pages',len(store['rows']),'total',store.get('total'))
