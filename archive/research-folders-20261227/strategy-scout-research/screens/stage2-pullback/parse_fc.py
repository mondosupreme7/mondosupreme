import re,html,sys
from bs4 import BeautifulSoup
for s in sys.argv[1:]:
    b=BeautifulSoup(open(f'sa_fc_{s}.html').read(),'html.parser')
    print('==',s.upper())
    for tb in b.find_all('table'):
        hdr=[c.get_text(' ',strip=True) for c in tb.find_all('th')]
        if not any('Action' in h for h in hdr): continue
        for tr in tb.find_all('tr')[1:]:
            cells=[c.get_text(' ',strip=True) for c in tr.find_all('td')]
            # dedupe repeated
            print('  ', ' | '.join(cells))
