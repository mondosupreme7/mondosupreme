import re,html as H
def text(f):
    h=open(f,encoding='utf-8',errors='ignore').read()
    t=re.sub(r'<script.*?</script>','',h,flags=re.S)
    t=re.sub(r'<[^>]+>','|',t); t=H.unescape(t); return re.sub(r'\|+','|',t)
for t in ['dino','mpc','hig','all','gddy']:
    s=text(f'sa/{t}_fc.html')
    print('=====',t,len(s))
    for kw in ['Earnings Date','Price Target','Analyst Consensus']:
        for m in list(re.finditer(kw,s))[:1]:
            print('  ',kw,'::',s[m.start():m.start()+200])
    o=text(f'sa/{t.upper()}_ov.html')
    for kw in ['Earnings Date','Analysts','Price Target']:
        m=o.find(kw); print('  ov',kw,'::',o[m:m+80] if m>=0 else None)
