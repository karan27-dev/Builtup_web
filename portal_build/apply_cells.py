"""Put 300 m2 cell predictions (OUT_DIR/cells_pred.csv from tools/cells_300.py predict) into portal/site/data.json:
patch.cells = [[i, j, pred, score], ...]  (i, j = floor(UTM43N E / sqrt(300)), floor(N / sqrt(300)))
usage: python apply_cells.py <OUT_DIR>"""
import csv, json, sys
D = '/Users/karan/Desktop/Kerala/portal/site/data.json'
d = json.load(open(D)); by = {}
for r in csv.DictReader(open(f'{sys.argv[1]}/cells_pred.csv')):
    s = r['score']; by.setdefault(r['patch_id'], []).append([int(r['i']), int(r['j']), r['pred'], round(float(s), 3) if s not in ('', 'nan') else None])
n = 0
for p in d['patches']:
    if p['id'] in by: p['cells'] = by[p['id']]; n += 1
json.dump(d, open(D, 'w'), separators=(',', ':'))
print('patches with cells', n, 'of', len(d['patches']))
