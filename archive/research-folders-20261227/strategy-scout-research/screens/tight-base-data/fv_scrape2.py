
import re, json, subprocess, sys, time
UA='Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36'
def get(url):
    return subprocess.run(['curl','-sL','-A',UA,url],capture_output=True,text=True).stdout
def parse(h):
    m=re.search(r'<script type="application/json" data-ssr-props[^>]*>(.*?)</script>',h,re.S)
    return json.loads(m.group(1))
def scrape(view, filt, order=None):
    rows=[]; r=1
    while True:
        url=f'https://finviz.com/screener.ashx?v={view}&f={filt}&r={r}'+(f'&o={order}' if order else '')
        d=parse(get(url))['data']
        rows+=d['rows']
        tot=d['totalCount']
        if r+20>tot: break
        r+=20; time.sleep(0.4)
    return rows, tot
if __name__=='__main__':
    view, filt, out = sys.argv[1], sys.argv[2], sys.argv[3]
    order = sys.argv[4] if len(sys.argv)>4 else None
    rows, tot = scrape(view, filt, order)
    json.dump({'total':tot,'rows':rows}, open(out,'w'))
    print(view, filt, 'total', tot, 'got', len(rows))
    print(json.dumps(rows[0])[:2000])
