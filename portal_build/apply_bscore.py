"""Put the Branch B logistic score (out-of-fold, village-held-out: training_data/branchB_oof.csv) into portal data.json
as patch.bscore + patch.btier. Display only: Branch B patches stay kept and TP/FP tags are unchanged.
Tiers: B-TOP >= 0.60 (CV precision ~0.70) · B-HIGH 0.50-0.60 · B-MID 0.40-0.50 · B-LOW < 0.40 (likely existing roof)."""
import csv, json
D = '/Users/karan/Desktop/Kerala/portal/site/data.json'
S = {r['id']: float(r['oof_l2']) for r in csv.DictReader(open('/Users/karan/Desktop/Kerala/combined_pipeline/training_data/branchB_oof.csv'))}
d = json.load(open(D)); n = 0
for p in d['patches']:
    if p['br'] == 'B' and p['id'] in S:
        s = S[p['id']]; p['bscore'] = round(s, 3); n += 1
        p['btier'] = 'B-TOP' if s >= .6 else 'B-HIGH' if s >= .5 else 'B-MID' if s >= .4 else 'B-LOW'
json.dump(d, open(D, 'w'), separators=(',', ':'))
print('Branch B patches scored', n, 'of', sum(p['br'] == 'B' for p in d['patches']))
