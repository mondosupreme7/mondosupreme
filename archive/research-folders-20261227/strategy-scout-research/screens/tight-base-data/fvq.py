
import re,sys,html
for t in sys.argv[1:]:
    h=open(f'fvq_{t}.html').read()
    txt=html.unescape(re.sub(r'<[^>]+>','|',re.sub(r'<script.*?</script>','',h,flags=re.S)))
    txt=re.sub(r'[|\s]+','|',txt)
    for k in ['Earnings','Market Cap','Avg Volume','SMA20','SMA50','SMA200','Price']:
        m=re.search(r'\|'+k+r'\|([^|]+)',txt)
        print(t,k,m.group(1) if m else '?')
