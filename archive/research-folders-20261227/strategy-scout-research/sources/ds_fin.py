import requests, re, io
from bs4 import BeautifulSoup
import pandas as pd
UA='Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36'
url='https://www.dividendstocks.com/tools/dividend-contenders-list/'
def form(soup):
    data={}
    for inp in soup.find_all('input'):
        n=inp.get('name'); t=inp.get('type','text')
        if not n: continue
        if t=='hidden': data[n]=inp.get('value','')
        elif t in ('checkbox','radio') and inp.has_attr('checked'): data[n]=inp.get('value','on')
    for sel in soup.find_all('select'):
        opts=[o.get('value') for o in sel.find_all('option') if o.has_attr('selected')]
        if opts: data[sel.get('name')]=opts
    return data
out=[]
sec='Finance'
for cap in ['MegaCap','LargeCap','MidCap','SmallCap','MicroCap','NanoCap']:
    s=requests.Session(); s.headers['User-Agent']=UA
    soup=BeautifulSoup(s.get(url,timeout=30).text,'html.parser')
    d=form(soup); lt='ctl00$cphPrimaryContent$tlsFilter$lstSector'
    d[lt]=sec; d['__EVENTTARGET']=lt; d['__EVENTARGUMENT']=''
    soup=BeautifulSoup(s.post(url,data=d,timeout=30).text,'html.parser')
    d=form(soup); ck='ctl00$cphPrimaryContent$tlsFilter$chk__'+cap
    d[lt]=sec; d[ck]=cap; d['__EVENTTARGET']=ck; d['__EVENTARGUMENT']=''
    r=s.post(url,data=d,timeout=30)
    m=re.search(r'Showing the top (\d+)',r.text)
    try:
        t=pd.read_html(io.StringIO(r.text))[0]
    except Exception as e:
        print(cap,e); continue
    print(cap,t.shape,m.group(0) if m else '', flush=True)
    t['cap']=cap; out.append(t)
df=pd.concat(out); df.to_csv('ds_contenders_fin_caps.csv',index=False)
print(df.Company.nunique())
