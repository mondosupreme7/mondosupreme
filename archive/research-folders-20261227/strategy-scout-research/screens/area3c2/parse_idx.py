import glob,re,collections,pickle
rows=[]
want={'SC 13D','SCHEDULE 13D','SC 13D/A','SCHEDULE 13D/A','SC 13G','SCHEDULE 13G','4','10-12B','SC TO-T','SC TO-I'}
for f in sorted(glob.glob('/workspace/strategy-scout-research/sources/area3c2_formidx/form_*.idx')):
    for line in open(f,errors='ignore'):
        ft=line[:16].strip()
        if ft not in want: continue
        m=re.match(r'(.{16})(.*?)\s+(\d+)\s+(\d{4}-\d{2}-\d{2})\s+(edgar/data/\d+/(\S+?)\.txt)',line)
        if not m: continue
        rows.append((ft,m.group(2).strip(),int(m.group(3)),m.group(4),m.group(6)))
pickle.dump(rows,open('idx_rows.pkl','wb'))
print(len(rows), collections.Counter(r[0] for r in rows))
