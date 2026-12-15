"""Thrissur plain test: merge 6 shard outputs (p1 + p3) and score with L1 v1 (package) and v3 (Ernakulam all labels).
Out: thrissur_plain/dw_patches.geojson, dw_features.csv, dw_funnel.csv, scores.csv"""
import sys, json, glob, pandas as pd
sys.path.insert(0, '/Users/karan/Desktop/Kerala/combined_pipeline/pipeline')
from l1_model import prep, score
D = '/Users/karan/Desktop/Kerala/district_run/thrissur_plain'
feats = [f for p in sorted(glob.glob(f'{D}/shard*/dw_patches.geojson')) for f in json.load(open(p))['features']]
json.dump({'type': 'FeatureCollection', 'features': feats}, open(f'{D}/dw_patches.geojson', 'w'))
pd.concat([pd.read_csv(p) for p in sorted(glob.glob(f'{D}/shard*/dw_funnel.csv'))]).to_csv(f'{D}/dw_funnel.csv', index=False)
F = pd.concat([pd.read_csv(p) for p in sorted(glob.glob(f'{D}/shard*/dw_features.csv'))]); F.to_csv(f'{D}/dw_features.csv', index=False)
P = pd.DataFrame([f['properties'] for f in feats])
x = prep(F.merge(P[['id', 'area_m2', 'village', 'village_code']], on='id', how='right'))
x['s_v1'] = score(x, json.load(open('/Users/karan/Desktop/Kerala/combined_pipeline/model/model_L1.json')))
x['s_v3'] = score(x, json.load(open('/Users/karan/Desktop/Kerala/district_run/ernakulam/combined_plain/model_L1_v3.json')))
x[['id', 'village_code', 'village', 'area_m2', 's_v1', 's_v3']].round(3).to_csv(f'{D}/scores.csv', index=False)
print('patches', len(P), 'features', len(F), 'villages with patches', P.village_code.nunique())
for c in (0.4, 0.5, 0.65): print(f'cut {c}: v1 {(x.s_v1 >= c).sum()}  v3 {(x.s_v3 >= c).sum()}')
