#!/usr/bin/env python3
"""Finalize delisted-symbol CIK mapping: pass 1 + pass 2 + reviewed manual assignments; drop wrong picks.
Manual assignments were checked against the EDGAR company name for that CIK (listed in comments)."""
import json, os, time, gzip, urllib.request, urllib.error
CACHE="/workspace/catalyst-gap-dilution/cache"; EDG=f"{CACHE}/edgar"
UA={'User-Agent':'mondosupreme paper-trading research bot research@mondosupreme.com','Accept-Encoding':'gzip'}
def get(url):
    for a in range(4):
        try:
            time.sleep(0.15)
            r=urllib.request.urlopen(urllib.request.Request(url,headers=UA),timeout=45); b=r.read()
            return gzip.decompress(b) if r.headers.get('Content-Encoding')=='gzip' else b
        except urllib.error.HTTPError as e:
            if e.code==404: return None
            time.sleep(3+4*a)
        except Exception: time.sleep(3+4*a)
    return None
def cached(rel,url):
    p=f"{EDG}/{rel}"
    if os.path.exists(p): return open(p,'rb').read()
    b=get(url)
    if b is not None: open(p,'wb').write(b)
    return b
m={k:int(v) for k,v in json.load(open(f"{CACHE}/nocik_mapping.json")).items()}
p2=json.load(open(f"{CACHE}/nocik_added_pass2.json"))
for s,(c,why,n) in p2.items(): m[s]=int(c)
drop={ # wrong automatic picks
 "APF":"Bank of Montreal (structured note)","MSF":"Bank of Montreal (structured note)",
 "CCA":"CCA Investments Trust (initials collision; CCA was not resolved)",
 "GGP":"Brookfield Property REIT (successor; GGP Inc. not resolved)","OAK":"Brookfield Oaktree Holdings (successor)",
 "TERP":"TerraForm Power NY Holdings (subsidiary)","RVEN":"Pacific Oak Residential Trust (uncertain)","KONE":"Luokung (uncertain)"}
for s in drop: m.pop(s,None)
manual={ # symbol: (cik, EDGAR name) -- reviewed
 "ACOR":(1008848,"Acorda Therapeutics"),"AFSI":(1365555,"Amtrust Financial Services"),"ALDR":(1423824,"Alder Biopharmaceuticals"),
 "ANDV":(50104,"Andeavor"),"APU":(932628,"AmeriGas Partners"),"ARRS":(1645494,"ARRIS International"),"BKS":(890491,"Barnes & Noble"),
 "CATM":(1671013,"Cardtronics"),"CAVM":(1175609,"Cavium"),"CBLK":(1366527,"Carbon Black"),"CHSP":(1473078,"Chesapeake Lodging Trust"),
 "COBZ":(1028734,"CoBiz Financial"),"COL":(1137411,"Rockwell Collins"),"CTWS":(276209,"Connecticut Water Service"),
 "CYOU":(1458696,"Changyou.com"),"DATA":(1303652,"Tableau Software"),"DVMT":(1571996,"Dell Technologies (Class V)"),
 "DWCH":(792130,"Datawatch"),"DYNC":(1379895,"Dynegy"),"EGL":(1544229,"Engility"),"EGN":(277595,"Energen"),
 "ENLK":(1179060,"EnLink Midstream Partners"),"ESND":(355999,"Essendant"),"ESRX":(1532063,"Express Scripts Holding"),
 "EVHC":(1578318,"Envision Healthcare Holdings"),"FDC":(883980,"First Data"),"FNSR":(1094739,"Finisar"),"GG":(919239,"Goldcorp"),
 "GHDX":(1131324,"Genomic Health"),"GNBC":(1606363,"Green Bancorp"),"HDP":(1610532,"Hortonworks"),"IMDZ":(1437786,"Immune Design"),
 "IVTY":(1393020,"Invuity"),"KERX":(1114220,"Keryx Biopharmaceuticals"),"KS":(1325281,"Kapstone Paper"),"LHO":(1053532,"LaSalle Hotel Properties"),
 "LTXB":(1487052,"LegacyTexas Financial"),"LXFT":(1538375,"Luxoft"),"MITL":(1170534,"Mitel Networks"),"MXWL":(319815,"Maxwell Technologies"),
 "NTRI":(1096376,"NutriSystem"),"NXEO":(1604416,"Nexeo Solutions"),"OCLR":(1110647,"Oclaro"),"ORBK":(749037,"Orbotech"),
 "ORIG":(1447382,"Ocean Rig UDW"),"RDC":(85408,"Rowan Companies"),"RTEC":(1094392,"Rudolph Technologies"),"SCG":(754737,"SCANA"),
 "SHPG":(936402,"Shire"),"SVU":(95521,"SuperValu"),"SXCP":(1555538,"SunCoke Energy Partners"),"TOWR":(1485469,"Tower International"),
 "TRCO":(726513,"Tribune Media"),"TSRO":(1491576,"Tesaro"),"UBNK":(1501364,"United Financial Bancorp"),"VSM":(1660690,"Versum Materials"),
 "VVC":(1096385,"Vectren"),"WP":(1533932,"Worldpay"),"XCRA":(357020,"Xcerra"),
 "ITMR":(1613170,"Itamar Medical"),"KL":(1713443,"Kirkland Lake Gold"),"MANT":(892537,"ManTech"),"NTUS":(878526,"Natus Medical"),
 "STAY":(1581164,"Extended Stay America"),"STMP":(1082923,"Stamps.com"),"SYKE":(1010612,"Sykes Enterprises"),
 "TLC":(1722890,"Taiwan Liposome"),"TSU":(1066116,"TIM Participacoes"),"VEDL":(1370431,"Vedanta"),"ZAGG":(1296205,"ZAGG"),
 "ESXB":(1323648,"Community Bankers Trust"),"GFN":(1342287,"General Finance"),"PAE":(1720821,"PAE"),"MGP":(1656936,"MGM Growth Properties"),
}
bad=[]
for s,(c,n) in manual.items():
    b=cached(f"sub/{c}.json", f"https://data.sec.gov/submissions/CIK{c:010d}.json")
    j=json.loads(b) if b else {}
    nm=j.get("name","")
    ok = nm.split()[0].upper()[:4]==n.split()[0].upper()[:4] or n.split()[0].upper() in nm.upper()
    if not ok: bad.append((s,c,n,nm))
    m[s]=c
    for f in j.get("filings",{}).get("files",[]):
        if f.get("filingTo","")>="2014-01-01" and f.get("filingFrom","")<="2021-01-01":
            cached(f"sub/{f['name']}", f"https://data.sec.gov/submissions/{f['name']}")
    cached(f"shares/{c}.json", f"https://data.sec.gov/api/xbrl/companyconcept/CIK{c:010d}/dei/EntityCommonStockSharesOutstanding.json")
print("manual name mismatches:", bad)
# fetch for pass2 additions too
for s,(c,why,n) in p2.items():
    if s not in m: continue
    b=cached(f"sub/{c}.json", f"https://data.sec.gov/submissions/CIK{c:010d}.json")
    j=json.loads(b) if b else {}
    for f in j.get("filings",{}).get("files",[]):
        if f.get("filingTo","")>="2014-01-01" and f.get("filingFrom","")<="2021-01-01":
            cached(f"sub/{f['name']}", f"https://data.sec.gov/submissions/{f['name']}")
    cached(f"shares/{c}.json", f"https://data.sec.gov/api/xbrl/companyconcept/CIK{c:010d}/dei/EntityCommonStockSharesOutstanding.json")
json.dump(m, open(f"{CACHE}/nocik_mapping_final.json","w"), indent=0)
json.dump(drop, open(f"{CACHE}/nocik_dropped.json","w"), indent=1)
print("final mapped symbols", len(m))
