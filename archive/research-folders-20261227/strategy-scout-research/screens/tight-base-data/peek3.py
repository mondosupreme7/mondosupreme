
import re,sys
h=open(sys.argv[1]).read()
m=h.find('totalCount')
s=h.rfind('<script',0,m)
print(repr(h[s:s+1500]))
