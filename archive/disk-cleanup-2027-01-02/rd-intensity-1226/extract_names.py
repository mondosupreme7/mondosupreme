import zipfile, json, csv
z=zipfile.ZipFile('/workspace/prereg-struct-counts/companyfacts.zip')
with open('data/cf_names.csv','w',newline='') as f:
    w=csv.writer(f); w.writerow(['cik','name'])
    for n in z.namelist():
        if not n.endswith('.json'): continue
        try:
            j=json.loads(z.read(n))
            w.writerow([int(j['cik']), j.get('entityName','')])
        except Exception as e:
            pass
