import re,html as H
for t in ['DINO','MPC','HIG','ALL','GDDY']:
    h=open(f'fvq_{t}.html',encoding='utf-8',errors='ignore').read()
    print('=====',t)
    # news table
    i=h.find('news-table')
    seg=h[i:i+60000] if i>=0 else ''
    rows=re.findall(r'<tr[^>]*>(.*?)</tr>',seg,re.S)
    n=0
    for r in rows:
        cells=re.findall(r'<td[^>]*>(.*?)</td>',r,re.S)
        if len(cells)>=2:
            d=re.sub('<[^>]+>','',cells[0]).strip()
            a=re.sub('<[^>]+>','',cells[1]).strip()
            href=re.search(r'href="([^"]+)"',cells[1])
            print('  ',H.unescape(d),'|',H.unescape(a),'|',href.group(1) if href else '')
            n+=1
        if n>=14: break
    tx=re.sub(r'<script.*?</script>','',h,flags=re.S)
    tx=re.sub(r'<[^>]+>','|',tx); tx=H.unescape(tx); tx=re.sub(r'\|+','|',tx)
    for k in ['Earnings','EPS/Sales Surpr.','SMA20','SMA50','SMA200','RSI (14)','ATR (14)','Target Price','Recom','Short Float','Insider Trans']:
        j=tx.find('|'+k+'|'); print('   ',k,'::',tx[j+len(k)+2:j+len(k)+40].replace('\n',' ') if j>=0 else None)
