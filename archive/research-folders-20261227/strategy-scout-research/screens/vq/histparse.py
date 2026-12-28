import re,html as H,json,glob
def rows(f):
    h=open(f,encoding='utf-8',errors='ignore').read()
    t=re.sub(r'<script.*?</script>','',h,flags=re.S)
    t=re.sub(r'<[^>]+>','|',t); t=H.unescape(t); t=re.sub(r'\|+','|',t)
    i=t.find('Date|Open'); parts=[x.strip() for x in t[i:].split('|') if x.strip()]
    out=[]; k=8
    fl=lambda s: float(s.replace(',',''))
    while k+7<len(parts):
        if re.match(r'^[A-Z][a-z]{2} \d{1,2}, \d{4}$',parts[k]):
            try: out.append(dict(d=parts[k],o=fl(parts[k+1]),h=fl(parts[k+2]),l=fl(parts[k+3]),c=fl(parts[k+4]),adj=fl(parts[k+5]),v=fl(parts[k+7])))
            except Exception as e: break
            k+=8
        else: break
    return out
if __name__=='__main__':
    allr={}
    for f in sorted(glob.glob('hist/*.html')):
        t=f.split('/')[-1][:-5]; r=rows(f); allr[t]=r
        print(t,len(r),r[0]['d'] if r else None,r[0]['c'] if r else None,r[-1]['d'] if r else None)
    json.dump(allr,open('hist.json','w'))
