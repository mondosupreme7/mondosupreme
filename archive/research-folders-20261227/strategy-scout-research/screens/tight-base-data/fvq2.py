
import re,sys,html
for t in sys.argv[1:]:
    h=open(f'fvq_{t}.html').read()
    txt=html.unescape(re.sub(r'<[^>]+>','|',re.sub(r'<script.*?</script>','',h,flags=re.S)))
    txt=re.sub(r'[|\s]+','|',txt)
    m=re.search(r'\|Earnings\|([^|]+\|[^|]+\|?[^|]*)',txt)
    print(t, m.group(1) if m else '?')
