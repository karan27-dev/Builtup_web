"""Put labels.csv of a run into portal/site/data.json (label + TP/FP/FN/TN tag) without re-downloading images.
usage: python3 apply_labels.py <OUT_DIR>"""
import sys, csv, json
O = sys.argv[1]; S = '/Users/karan/Desktop/Kerala/portal/site/data.json'
L = {r['id']: r for r in csv.DictReader(open(f'{O}/labels.csv'))}
D = json.load(open(S)); n = 0
for p in D['patches']:
    r = L.get(p['id'])
    if not r: continue
    p['label'] = r['label']; p['note'] = r.get('note', ''); pos = r['label'] in ('NEW', 'CLR'); n += 1
    p['tag'] = '' if r['label'] == 'NOIMG' else ('TP' if p['kept'] and pos else 'FP' if p['kept'] else 'FN' if pos else 'TN')
json.dump(D, open(S, 'w'), separators=(',', ':')); print('labelled', n, 'of', len(D['patches']))
