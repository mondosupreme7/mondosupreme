import pandas as pd, numpy as np, pickle
M=pd.read_csv('data/members_dev.csv')
C=pd.read_pickle('data/cands.pkl')
R=pd.read_pickle('data/resolve1.pkl')
M=M.merge(C[['label','company','nc','tc','all']],on=['label','company'],how='left')
A=pd.read_parquet('data/any_annual_filing.parquet')
by={c:np.sort(g.filed.values) for c,g in A.groupby('cik')}
def has(c,d):
    f=by.get(int(c))
    if f is None: return False
    d=np.datetime64(d)
    return bool(((f<d)&(f>=d-np.timedelta64(550,'D'))).any())
def ever(c):
    return int(c) in by
fix={'GOOGL':1288776,'DXC':23082,'VTRS':69499,'WBA':104207,'SKYD':813828,'VIAV':912093,'HNZ-201306':46640,
 'ABI-200811':None}
manual={
'ABS-200606':1284719,'AGN':850693,'AGN-201503':850693,'ASH':1305014,'AT-200711':65873,'AV-200710':1116521,'BBBY-202305':886158,
'BJS-201004':864328,'BMET-200709':351346,'BNY':1390777,'BOL-200710':10427,'BSC-200805':777001,'CBE-201211':1141982,'CHIR-200604':706539,
'CI':701221,'CITGQ-200912':1171825,'CTX-200908':18532,'DCNAQ-200801':26780,'DD-201708':30554,'DIS':1001039,'DPHIQ-200910':1072342,
'EDS-200808':1007456,'ESRX-201812':885721,'FRX-201406':38074,'FSH-200611':880430,'JNY-201404':None,'LEHMQ-201203':806085,'LLL':1039101,
'MDT':64670,'MEL-200706':None,'MER-200812':None,'MTLQQ-201103':40730,'SYY':96021,'XRX':108772,'SNDK-201605':1000180,'VIAB':1339947,
'LIFE-201402':1073431,'OKE':74154,'BLK':1364742,'ADT-201604':1546640,'NAVI':1593538,
'ACV-201105':3327,'AET-201811':1122304,'BEAM-201404':None,'BUD-200811':None,'LSI-201405':703360,'SCHW':316709,'GOOGL':1288776,
'AMT':1053507,'J':52988,'WM':None,
}
# fill manual None by lookup later
rows=[]
for _,r in M.iterrows():
    d=pd.Timestamp(r.reb_date)
    nc=set(int(c) for c in r.nc) if isinstance(r.nc,(list,np.ndarray)) else set()
    tc=set(int(c) for c in r.tc) if isinstance(r.tc,(list,np.ndarray)) else set()
    pick=None; how=None
    if r.label in fix and fix[r.label]: pick=fix[r.label]; how='fix'
    elif r.label=='WM':
        pick = 933136 if r.reb_year<=2008 else 823768; how='fix'
    elif r.label in manual and manual[r.label]: pick=manual[r.label]; how='manual'
    else:
        inter=nc&tc
        if len(inter)==1: pick=next(iter(inter)); how='both'
        elif len(nc)==1:
            pick=next(iter(nc)); how='name1'
            if len(tc)==1 and not ever(pick) and ever(next(iter(tc))):
                pick=next(iter(tc)); how='name1->ticker'
        elif len(tc)==1 and not nc: pick=next(iter(tc)); how='ticker1'
        else:
            pool=nc|tc
            wit=[c for c in pool if has(c,d)]
            if len(wit)==1: pick=wit[0]; how='only_with_filing'
            elif len(wit)>1:
                w2=[c for c in wit if c in nc]
                if len(w2)==1: pick=w2[0]; how='only_name_with_filing'
                else: pick=None; how='ambig'
            else:
                pick=None; how='nofiling_unresolved'
    rows.append((pick,how))
M['cik']=[a for a,b in rows]; M['how']=[b for a,b in rows]
M.to_csv('data/assigned.csv',index=False)
print(M.how.value_counts())
u=M.drop_duplicates(['label','company'])
print(u[u.how.isin(['ambig','nofiling_unresolved'])][['label','company','how','nc','tc']].to_string())
