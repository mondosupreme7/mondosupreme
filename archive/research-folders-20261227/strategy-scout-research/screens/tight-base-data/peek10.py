
import re, json, subprocess
UA='Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36'
h=subprocess.run(['curl','-sL','-A',UA,'https://finviz.com/screener.ashx?v=111&f=sh_avgvol_o1000&r=1'],capture_output=True,text=True).stdout
m=re.search(r'<script type="application/json" data-ssr-props[^>]*>(.*?)</script>',h,re.S)
d=json.loads(m.group(1))
for f in d['filters']['filters']:
    if f['key'] in ('cap','sh_avgvol','ta_perf','ta_pattern','sec','ind','geo'):
        s=json.dumps(f)
        print(f['key'], s[:1800]); print()
