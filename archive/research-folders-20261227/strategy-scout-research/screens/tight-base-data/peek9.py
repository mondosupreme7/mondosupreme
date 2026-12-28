
import json
s=json.load(open('fv_ov.json'))
rows=[x for k in sorted(s['rows'],key=int) for x in s['rows'][k]]
print(len(rows)); print(json.dumps(rows[0])[:1500])
print([ (x['text']['ticker'], x['numbers'].get('marketCap')) for x in rows[:3]+rows[-3:]])
