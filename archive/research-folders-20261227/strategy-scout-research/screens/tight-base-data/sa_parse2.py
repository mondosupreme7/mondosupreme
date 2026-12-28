
import re,sys
h=open(sys.argv[1]).read()
rows=re.findall(r'\{s:"([^"]+)",n:"([^"]*)"',h)
print(len(rows),rows[:2],rows[-1:])
i=h.find('count:');print(h[i:i+300])
