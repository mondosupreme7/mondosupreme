
import re, json
h=open('sa_scr.html').read()
rows=re.findall(r'\{s:"([^"]+)",n:"([^"]*)",marketCap:([0-9.eE+]+|null|void 0)?,price:([^,]*),change:([^,]*),industry:"([^"]*)",volume:([^,}]*)',h)
print(len(rows)); print(rows[:3]); print(rows[-2:])
