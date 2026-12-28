from analyze import *
import datetime as D
E=[ # ticker, report date, timing (b=before open, a=after close, u=unknown)
('TOL','2026-12-07','a'),('GME','2026-12-07','u'),
('AZO','2026-12-08','b'),('SUNB','2026-12-08','b'),('CNM','2026-12-08','b'),('OLLI','2026-12-08','b'),('KFY','2026-12-08','b'),('BRC','2026-12-08','b'),('ASO','2026-12-08','b'),('UNFI','2026-12-08','b'),('WLY','2026-12-08','b'),
('SNPS','2026-12-08','a'),('CASY','2026-12-08','a'),('NAVN','2026-12-08','a'),('AVAV','2026-12-08','a'),('BRZE','2026-12-08','a'),
('CHWY','2026-12-09','b'),('CPB','2026-12-09','b'),('AVGO','2026-12-09','a'),('ADBE','2026-12-09','a'),('LULU','2026-12-09','a'),('MTN','2026-12-09','a'),('IESC','2026-12-09','u'),('GEF','2026-12-09','u'),('THO','2026-12-09','u'),
('CIEN','2026-12-10','b'),('BIRK','2026-12-10','b'),('MANU','2026-12-10','b'),('UEC','2026-12-10','b'),('COST','2026-12-10','a'),('PL','2026-12-10','a'),
('ORCL','2026-12-14','a'),
('HEI','2026-12-15','a'),('NDSN','2026-12-15','a'),('TTC','2026-12-15','a'),('WOR','2026-12-15','a'),
('JBL','2026-12-16','b'),('ABM','2026-12-16','b'),('LEN','2026-12-16','a'),('WS','2026-12-16','u'),
('ACN','2026-12-17','b'),('CTAS','2026-12-17','b'),('GIS','2026-12-17','b'),('FDS','2026-12-17','b'),('KMX','2026-12-17','b'),('MU','2026-12-17','a'),('NKE','2026-12-17','a'),('BB','2026-12-17','a'),('CAG','2026-12-17','u'),
('CCL','2026-12-18','b'),('DRI','2026-12-18','b'),('LW','2026-12-18','u'),
('DRVN','2026-12-21','u'),('PAYX','2026-12-22','b'),('KBH','2026-12-22','a'),('EPAC','2026-12-22','u'),('GSHD','2026-12-23','u'),
]
def reaction(rows, rd, tm):
    rd=D.date.fromisoformat(rd)
    dates=[r['d'] for r in rows]
    if tm=='a':
        idx=next(i for i,d in enumerate(dates) if d>rd)
    else:
        idx=next(i for i,d in enumerate(dates) if d>=rd)
    return idx
out=[]
for t,rd,tm in E:
    try: rows,meta=load(t)
    except Exception as e: print(t,'ERR',e); continue
    i=reaction(rows,rd,tm)
    pre=rows[i-1]; rx=rows[i]
    gap=(rx['o']/pre['c']-1)*100
    day=(rx['c']/pre['c']-1)*100
    avg50=sum(r['v'] for r in rows[i-50:i])/50
    avg20=sum(r['v'] for r in rows[i-20:i])/20
    avg3m=sum(r['v'] for r in rows[-64:-1])/63  # exclude today partial
    cur=rows[-1]['c']
    post=rows[i:]
    out.append(dict(t=t,rd=rd,tm=tm,rxd=str(rx['d']),pre=pre['c'],o=rx['o'],h=rx['h'],l=rx['l'],c=rx['c'],gap=gap,day=day,v=rx['v'],avg50=avg50,avg20=avg20,adv3m=avg3m,cur=cur,posthi=max(r['h'] for r in post),postlo=min(r['l'] for r in post)))
import json; json.dump(out,open('reactions.json','w'),indent=1,default=str)
print(f"{'tk':6}{'rep':11}{'tm':3}{'react':11}{'pre':>9}{'open':>9}{'gap%':>7}{'day%':>7}{'low':>9}{'cur':>9}{'cur/pre%':>9}{'cur>EDlo':>9}{'vol':>11}{'avg50':>11}{'v/a50':>6}{'adv3m':>11}")
for o in out:
    print(f"{o['t']:6}{o['rd']:11}{o['tm']:3}{o['rxd']:11}{o['pre']:9.2f}{o['o']:9.2f}{o['gap']:7.1f}{o['day']:7.1f}{o['l']:9.2f}{o['cur']:9.2f}{(o['cur']/o['pre']-1)*100:9.1f}{str(o['cur']>o['l']):>9}{o['v']:11d}{o['avg50']:11.0f}{o['v']/o['avg50']:6.2f}{o['adv3m']:11.0f}")
