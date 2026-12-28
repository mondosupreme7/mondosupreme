
import re
h=open('sa_scr.html').read()
for k in ['marketCap','"s":"AAPL"','data:','AAPL']:
    i=h.find(k); print(k,i, repr(h[i-200:i+400]) if i>=0 else '')
