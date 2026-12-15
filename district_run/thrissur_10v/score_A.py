"""Branch A L1 v3 score without pandas (same maths as pipeline/l1_model.py)."""
import csv, json, math, os, sys
import numpy as np
sys.path.insert(0, '/Users/karan/Desktop/Kerala/combined_pipeline/pipeline')
from l1_model import load
O = os.environ['OUT_DIR']; m = load()
area = {f['properties']['id']: float(f['properties']['area_m2']) for f in json.load(open(f'{O}/dw_patches.geojson'))['features']}
rows = list(csv.DictReader(open(f'{O}/dw_features.csv')))
def g(r, k):
    try: return float(r[k])
    except (KeyError, ValueError, TypeError): return float('nan')
out = []
for r in rows:
    d = {}
    for c in ['trees', 'grass', 'crops', 'shrub_and_scrub', 'built', 'bare', 'water']:
        d[f'd_{c}'] = g(r, f'{c}_26_mean') - g(r, f'{c}_25_mean')
    d['d_feb'] = g(r, 'built_f26_mean') - g(r, 'built_f25_mean')
    d['log_area'] = math.log10(area[r['id']])
    for k in ('built', 'trees', 'bare', 'crops'): d[f'd_{k}_freq'] = g(r, f'{k}_freq_26') - g(r, f'{k}_freq_25')
    for k in ('ndvi', 'ndbi', 'bsi', 'bright', 'swir', 'vv', 'vh'): d[f'd_{k}'] = g(r, f'{k}_26') - g(r, f'{k}_25')
    x = np.array([d[f] if f in d else g(r, f) for f in m['features']])
    z = (x - np.array(m['scaler_mean'])) / np.array(m['scaler_scale'])
    s = 1 / (1 + math.exp(-(z @ np.array(m['coef']) + m['intercept'])))
    out.append((r['id'], int(area[r['id']]), round(float(s), 3) if not np.isnan(x).any() else ''))
with open(f'{O}/scores_A.csv', 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['id', 'area_m2', 'score']); w.writerows(out)
print('Branch A scored', len(out), 'missing', sum(o[2] == '' for o in out))
