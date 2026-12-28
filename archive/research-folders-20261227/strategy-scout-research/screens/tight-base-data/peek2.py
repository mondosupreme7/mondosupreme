
import re,sys
h=open(sys.argv[1]).read()
for m in re.finditer(r'totalCount',h):
    print(m.start(), repr(h[m.start()-200:m.start()+800]))
    break
print(len(h))
i=h.find('tab-link')
print(repr(h[i-500:i+3000]))
