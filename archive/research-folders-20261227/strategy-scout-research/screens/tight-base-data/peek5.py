
import fv_scrape2 as f, re
for url in ['https://finviz.com/screener.ashx?v=141&f=cap_2to50,sh_avgvol_o1000&r=1','https://finviz.com/screener.ashx?v=141&f=cap_2to50,sh_avgvol_o1000']:
    h=f.get(url)
    m=re.search(r'<script type="application/json" data-ssr-props[^>]*>(.*?)</script>',h,re.S)
    print(url, len(h), m is None, h.count('application/json'))
