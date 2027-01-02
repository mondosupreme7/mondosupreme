import json,os,re,glob,sys
sys.path.insert(0,'/workspace/lag7')
sys.argv=['x']
exec(open('/workspace/lag7/scratch/inst_probe.py').read().split("if __name__")[0])
MULTI={1326801:[1326801],1067983:[1067983],1403161:[1403161],1141391:[1141391],1090727:[1090727],320187:[320187],1744489:[1001039,1744489],1652044:[1288776,1652044]}
recs=[]
for comp,ciks in MULTI.items():
    for cik in ciks:
        for r in filings(cik):
            if r[0]<'2008-06-01': continue
            f=f'/workspace/lag7/data/edgar/inst/{cik}_{r[3]}.xml'
            if not os.path.exists(f) or os.path.getsize(f)==0: 
                recs.append(dict(comp=comp,cik=cik,filed=r[0],acc_time=r[1],form=r[2],accn=r[3],shares=None,detail='no_xbrl')); continue
            xml=open(f,encoding='utf-8',errors='replace').read()
            sh=shares(xml)
            # latest instant
            insts=[x[0] for x in sh if x[0]]
            if not insts:
                recs.append(dict(comp=comp,cik=cik,filed=r[0],acc_time=r[1],form=r[2],accn=r[3],shares=None,detail='no_tag')); continue
            li=max(insts)
            vals=[x for x in sh if x[0]==li]
            cls={}
            undim=None
            for _,mem,v in vals:
                if v is None: continue
                if mem: cls[mem[-1]]=v
                else: undim=v
            recs.append(dict(comp=comp,cik=cik,filed=r[0],acc_time=r[1],form=r[2],accn=r[3],instant=li,undim=undim,classes=cls))
json.dump(recs,open('/workspace/lag7/data/edgar/multi_shares.json','w'),indent=0)
for x in recs:
    print(x['comp'],x['filed'],x['form'],x.get('instant'),x.get('undim'),x.get('classes'),x.get('detail',''))
