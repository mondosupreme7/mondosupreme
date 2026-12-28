import re, requests, sys
from html.parser import HTMLParser
from bs4 import BeautifulSoup
UA='Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36'
url=sys.argv[1]; out=sys.argv[2]
s=requests.Session(); s.headers['User-Agent']=UA
r=s.get(url); soup=BeautifulSoup(r.text,'html.parser')
data={}
for inp in soup.find_all('input'):
    n=inp.get('name'); t=inp.get('type','text')
    if not n: continue
    if t in ('hidden','text'): data[n]=inp.get('value','')
    elif t in ('checkbox','radio') and inp.has_attr('checked'): data[n]=inp.get('value','on')
for sel in soup.find_all('select'):
    n=sel.get('name')
    opts=[o.get('value') for o in sel.find_all('option') if o.has_attr('selected')]
    if opts: data[n]=opts
target='ctl00$cphPrimaryContent$tlsFilter$rad_resultlimit_all'
data['__EVENTTARGET']=target; data['__EVENTARGUMENT']=''
data[target]='rad_resultlimit_all'
r2=s.post(url,data=data)
open(out,'w').write(r2.text)
print(r2.status_code,len(r2.text))
