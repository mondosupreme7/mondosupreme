
import fv_scrape2 as f, re
h=f.get('https://finviz.com/screener.ashx?v=141&f=cap_2to50,sh_avgvol_o1000&r=1')
i=h.find('totalCount'); s=h.rfind('<script',0,i)
print([hex(ord(c)) for c in h[s:s+60]])
m=re.search(r'<script type="application/json" data-ssr-props[^>]*>(.*?)</script>',h,re.S)
print(m is None)
