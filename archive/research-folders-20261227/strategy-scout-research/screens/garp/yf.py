import json,yfinance as yf,pandas as pd,time
d=json.load(open('finviz_all.json'))
lead={'Utilities','Consumer Defensive','Real Estate','Consumer Cyclical','Healthcare','Communication Services','Financial','Energy','Basic Materials','Industrials'}
c=[v['ticker'] for v in d.values() if v['sector'] in lead and (v.get('marketCap') or 0)>=2000 and v.get('PEG') is not None and v['PEG']<1.5 and v.get('debtEq') is not None and v['debtEq']<0.5 and (v.get('epsYoY') or -99)>15 and (v.get('epsYoY1') or -99)>15]
print(len(c))
px=yf.download(c+['SPY'],period='2y',auto_adjust=False,progress=False,threads=True)
px['Close'].to_csv('cand_close.csv'); px['Volume'].to_csv('cand_vol.csv')
out={}
for t in c:
    tk=yf.Ticker(t); o={}
    for n,attr in [('ee','earnings_estimate'),('cal','calendar'),('info','info')]:
        try:
            x=getattr(tk,attr)
            if n=='ee': o['ee']=x.reset_index().astype(str).to_dict('records')
            elif n=='cal': o['cal']={k:str(v) for k,v in x.items()}
            else: o['info']={k:x.get(k) for k in ['pegRatio','trailingPegRatio','debtToEquity','forwardPE','marketCap','averageVolume','fiftyDayAverage','twoHundredDayAverage','earningsTimestamp','sector','industry','longName','shortName']}
        except Exception as e: o[n+'_err']=str(e)
    out[t]=o; time.sleep(0.3)
json.dump(out,open('yahoo_cand.json','w'),indent=1,default=str)
print('done')
