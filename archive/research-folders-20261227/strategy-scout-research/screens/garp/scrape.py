import re,json,subprocess,time,sys,csv
UA="Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"
sectors={'utilities':'Utilities','consumerdefensive':'Consumer Defensive','realestate':'Real Estate','consumercyclical':'Consumer Cyclical','healthcare':'Healthcare','communicationservices':'Communication Services','financial':'Financial','energy':'Energy','basicmaterials':'Basic Materials','industrials':'Industrials','technology':'Technology'}
def get(url):
    for a in range(3):
        p=subprocess.run(['curl','-sL','-A',UA,url],capture_output=True,text=True)
        if '"data":{"rows"' in p.stdout: return p.stdout
        time.sleep(3)
    return p.stdout
def rows(h):
    i=h.find('"data":{"rows":')
    if i<0: return [],0
    dec=json.JSONDecoder()
    arr,_=dec.raw_decode(h[i+len('"data":{"rows":'):])
    tot=re.findall(r'#\d+ / (\d+) Total',h)
    return arr,int(tot[0]) if tot else 0
data={}
for s,name in sectors.items():
    for v in [121,161,171]:
        start=1
        while True:
            h=get(f"https://finviz.com/screener.ashx?v={v}&f=geo_usa,sec_{s}&r={start}")
            arr,tot=rows(h)
            if not arr: print('fail',s,v,start,file=sys.stderr); break
            for r in arr:
                t=r['text']['ticker']
                d=data.setdefault(t,{'ticker':t,'sector':name})
                d.update({k:v2 for k,v2 in r['text'].items() if k in('company','industry','earningsDate')})
                d.update(r['numbers'])
                if 'range52w' in r: d['low52w_px']=r['range52w']['low']; d['high52w_px']=r['range52w']['high']
            start+=20
            time.sleep(0.6)
            if start>tot: break
    print(name,tot,len(data),file=sys.stderr)
json.dump(data,open('finviz_all.json','w'))
