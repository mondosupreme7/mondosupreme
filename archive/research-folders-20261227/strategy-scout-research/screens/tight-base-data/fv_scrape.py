import re, json, subprocess, sys, time
UA='Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36'
def get(url):
    return subprocess.run(['curl','-sL','-A',UA,url],capture_output=True,text=True).stdout
def parse(h):
    s=[s for s in re.findall(r'<script[^>]*>(.*?)</script>',h,re.S) if 'totalCount' in s][0]
    return json.loads(s)
def scrape(view, filt):
    rows=[]; r=1
    while True:
        d=parse(get(f'https://finviz.com/screener.ashx?v={view}&f={filt}&r={r}'))
        rows+=d['data']['rows']
        tot=d['data']['totalCount']
        if r+20>tot: break
        r+=20; time.sleep(0.4)
    return rows, tot
if __name__=='__main__':
    view, filt, out = sys.argv[1], sys.argv[2], sys.argv[3]
    rows, tot = scrape(view, filt)
    json.dump({'total':tot,'rows':rows}, open(out,'w'))
    print(view, filt, 'total', tot, 'got', len(rows), 'unique', len({x['text']['ticker'] for x in rows}))
