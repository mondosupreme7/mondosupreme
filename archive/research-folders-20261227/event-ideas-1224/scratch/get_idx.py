import urllib.request, time, os
UA={'User-Agent':'StrategyTester research bot contact@example.com'}
for y in range(2002,2016):
    for q in range(1,5):
        dst=f'data/idx/form_{y}Q{q}.idx'
        if os.path.exists(dst) and os.path.getsize(dst)>1000: continue
        u=f'https://www.sec.gov/Archives/edgar/full-index/{y}/QTR{q}/form.idx'
        for k in range(3):
            try:
                b=urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=120).read(); open(dst,'wb').write(b); break
            except Exception as e:
                print('err',u,e); time.sleep(2)
        time.sleep(0.15)
print('done', len(os.listdir('data/idx')))
