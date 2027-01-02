import zipfile, json, pandas as pd
RD=['ResearchAndDevelopmentExpense','ResearchAndDevelopmentExpenseExcludingAcquiredInProcessCost','ResearchAndDevelopmentExpenseSoftwareExcludingAcquiredInProcessCost']
REV=['Revenues','RevenueFromContractWithCustomerExcludingAssessedTax','SalesRevenueNet','SalesRevenueGoodsNet','RevenueFromContractWithCustomerIncludingAssessedTax','SalesRevenueServicesNet','RevenuesNetOfInterestExpense','InterestAndDividendIncomeOperating','RegulatedAndUnregulatedOperatingRevenue']
AST=['Assets']
FORMS={'10-K','10-K/A','20-F','20-F/A','40-F','10-KT','10-K405'}
z=zipfile.ZipFile('/workspace/prereg-struct-counts/companyfacts.zip')
rows=[]
for n in z.namelist():
    if not n.endswith('.json'): continue
    try: j=json.loads(z.read(n))
    except: continue
    cik=int(j['cik']) if 'cik' in j else int(n.split('CIK')[1][:10])
    for ns in ('us-gaap','ifrs-full'):
        g=j.get('facts',{}).get(ns,{})
        for kind,tags in (('rd',RD),('rev',REV),('ast',AST)):
            for tag in tags:
                if tag not in g: continue
                for u,xs in g[tag].get('units',{}).items():
                    for x in xs:
                        if x.get('form') not in FORMS: continue
                        if kind!='ast':
                            if not x.get('start'): continue
                            days=(pd.Timestamp(x['end'])-pd.Timestamp(x['start'])).days
                            if days<330 or days>385: continue
                        rows.append((cik,kind,ns+':'+tag,x.get('filed'),x['end'],float(x['val']),x.get('form'),x.get('accn')))
F=pd.DataFrame(rows,columns=['cik','kind','tag','filed','end','val','form','accn'])
F['filed']=pd.to_datetime(F.filed); F['end']=pd.to_datetime(F.end)
F.to_parquet('data/facts_annual.parquet')
print(len(F), F.cik.nunique())
print(F.groupby('kind').filed.min())
