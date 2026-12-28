
import re, sys, html
for t in sys.argv[1:]:
    h=open(f'sa/{t}.html').read()
    txt=re.sub(r'<script.*?</script>','',h,flags=re.S)
    txt=re.sub(r'<style.*?</style>','',txt,flags=re.S)
    txt=html.unescape(re.sub(r'<[^>]+>','\n',txt))
    lines=[l.strip() for l in txt.split('\n') if l.strip()]
    print('=====',t.upper())
    for i,l in enumerate(lines):
        if re.search(r'Earnings Date|Ex-Dividend|Market Cap|52-Week Range|Previous Close', l):
            print('  ',l,'=>',lines[i+1] if i+1<len(lines) else '')
    # news headlines: look for 'News' section
    try:
        k=lines.index('News')
    except ValueError:
        k=None
    heads=[l for l in lines if len(l)>40 and not l.startswith('{')]
    for l in heads[:25]:
        print('   *',l[:200])
