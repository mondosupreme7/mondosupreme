
import sys,re
h=open(sys.argv[1]).read()
i=h.find('screener_table')
if i<0: i=h.find('screener-table')
print(i)
s=h[i:i+6000] if i>0 else h[:3000]
print(re.sub(r'\s+',' ',s))
