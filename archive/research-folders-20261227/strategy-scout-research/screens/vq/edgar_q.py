import json
from datetime import date
D=date.fromisoformat
def facts(t): return json.load(open(f'edgar/{t}_facts.json'))['facts']
def collect(t,tags):
    f=facts(t); best=None
    for ns in ('us-gaap','ifrs-full'):
        for tag in tags:
            if ns in f and tag in f[ns]:
                for u,arr in v_units(f[ns][tag]):
                    last=max(x['end'] for x in arr)
                    ann=[x['val'] for x in arr if 'start' in x and 350<=(D(x['end'])-D(x['start'])).days<=380 and x['end']>='2025-06-01']
                    size=max(ann) if ann else 0
                    key=(last,size)
                    if best is None or key>best[0]: best=(key,ns,tag,u,arr)
    return best
def v_units(v): return list(v['units'].items())
def quarters(arr):
    # map duration buckets by end
    q={}; ytd={}
    for x in arr:
        if 'start' not in x: continue
        days=(D(x['end'])-D(x['start'])).days
        key=x['end']
        if 80<=days<=100:
            if key not in q or x['filed']>=q[key]['filed']: q[key]=dict(val=x['val'],filed=x['filed'],form=x.get('form'),accn=x.get('accn'))
        elif days>100:
            ytd.setdefault(key,[]).append((days,x))
    for key,lst in ytd.items():
        if key in q: continue
        done=False
        for days,x in sorted(lst,key=lambda p:p[0]):
            prevs=[y for y in arr if 'start' in y and y['start']==x['start'] and 80<=(D(key)-D(y['end'])).days<=100]
            if prevs:
                y=sorted(prevs,key=lambda y:y['filed'])[-1]
                q[key]=dict(val=x['val']-y['val'],filed=x['filed'],form=x.get('form'),accn=x.get('accn'),derived=f'{days}d cum minus prior cum')
                done=True; break
    return q
REV=['RevenueFromContractWithCustomerExcludingAssessedTax','Revenues','RevenueFromContractWithCustomerIncludingAssessedTax','SalesRevenueNet','RevenuesNetOfInterestExpense']
OCF=['NetCashProvidedByUsedInOperatingActivities','CashFlowsFromUsedInOperatingActivities']
CAPEX=['PaymentsToAcquirePropertyPlantAndEquipment','PaymentsToAcquireProductiveAssets','PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities','PaymentsForCapitalImprovements']
def yoy(q,e):
    pe=[k for k in q if 350<=(D(e)-D(k)).days<=380]
    if pe and q[pe[0]]['val']: return round((q[e]['val']/q[pe[0]]['val']-1)*100,2)
def show(t):
    b=collect(t,REV); q=quarters(b[4])
    print('==',t,'rev',b[1],b[2],b[3])
    for e in sorted(q)[-4:]:
        print('   ',e,round(q[e]['val']/1e6,1),'yoy',yoy(q,e),q[e].get('derived',''),q[e]['form'],q[e]['accn'])
    bo=collect(t,OCF); bc=collect(t,CAPEX)
    oc=quarters(bo[4]); cx=quarters(bc[4]) if bc else {}
    print('   ocf',bo[2],'capex',bc[2] if bc else None)
    fcfs=[]
    for e in sorted(oc)[-4:]:
        c=cx.get(e); f=oc[e]['val']-(c['val'] if c else 0); fcfs.append(f)
        print('   ',e,'ocf',round(oc[e]['val']/1e6,1),'capex',round(c['val']/1e6,1) if c else None,'fcf',round(f/1e6,1),oc[e].get('derived',''))
    print('   TTM FCF', round(sum(fcfs)/1e6,1))
import sys
for t in sys.argv[1:]: show(t)
