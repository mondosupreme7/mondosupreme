
import fv_scrape2 as f, re
r=1
url=f'https://finviz.com/screener.ashx?v={141}&f={"cap_2to50,sh_avgvol_o1000"}&r={r}'
h=f.get(url)
print(url,len(h))
m=re.search(r'<script type="application/json" data-ssr-props[^>]*>(.*?)</script>',h,re.S)
print(m is None)
try:
    d=f.parse(h); print(d.keys())
except Exception as e:
    print('err',e); open('dbg.html','w').write(h)
