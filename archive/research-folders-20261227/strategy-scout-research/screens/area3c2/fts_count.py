import json, time, urllib.request, urllib.parse, sys
UA='Mondosupreme research bot (paper research) contact: research@example.com'
def q(phrase, forms, start, end):
    p={'q':phrase,'forms':forms,'dateRange':'custom','startdt':start,'enddt':end}
    url='https://efts.sec.gov/LATEST/search-index?'+urllib.parse.urlencode(p)
    req=urllib.request.Request(url, headers={'User-Agent':UA})
    for k in range(3):
        try:
            d=json.load(urllib.request.urlopen(req, timeout=60)); time.sleep(0.25)
            return d['hits']['total']['value'], d['hits']['total']['relation']
        except Exception as e:
            err=e; time.sleep(2)
    return None, str(err)
if __name__=='__main__':
    phrases=sys.argv[1].split('|'); forms=sys.argv[2]
    for ph in phrases:
        row=[]
        for y in range(2016,2027):
            v,rel=q(ph, forms, f'{y}-01-01', f'{y}-12-31'); row.append(v)
        print(ph, forms, row, 'sum', sum(x or 0 for x in row), flush=True)
