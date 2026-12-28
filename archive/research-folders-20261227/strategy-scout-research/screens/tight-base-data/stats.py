
import re,glob
for f in sorted(glob.glob('sa/*_stats.html')):
    h=open(f).read()
    out=[]
    for k in ['Earnings Date','Ex-Dividend Date']:
        m=re.search(r'title:"'+re.escape(k)+r'",value:"([^"]*)"',h)
        out.append(f"{k}: {m.group(1) if m else '?'}")
    print(f.split('/')[1].replace('_stats.html','').upper(), ' | '.join(out))
