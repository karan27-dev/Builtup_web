"""Step 2 of the pipeline: train the precision model on all 412 judged patches of the 6 pilot villages (logistic regression,
DW + Sentinel-2 + Sentinel-1 features, as s48 set 4) and score the batch-2 patches. Run with the GIS venv.
Decision thresholds come from the out-of-fold scores of the 6 villages: KEEP = top 50 %, HIGH = top 30 %.
Output: batch2/scores.csv"""
import pandas as pd, numpy as np, json
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
P = '/Users/karan/Desktop/Kerala/district_run/ernakulam/dw_pilot'; T = f'{P}/threshold_tuning'
def prep(d):
    for c in ['trees', 'grass', 'crops', 'shrub_and_scrub', 'built', 'bare', 'water']: d[f'd_{c}'] = d[f'{c}_26_mean'] - d[f'{c}_25_mean']
    d['d_feb'] = d.built_f26_mean - d.built_f25_mean; d['log_area'] = np.log10(d.area_m2.astype(float))
    for k in ('built', 'trees', 'bare', 'crops'): d[f'd_{k}_freq'] = d[f'{k}_freq_26'] - d[f'{k}_freq_25']
    for k in ('ndvi', 'ndbi', 'bsi', 'bright', 'swir', 'vv', 'vh'): d[f'd_{k}'] = d[f'{k}_26'] - d[f'{k}_25']
    return d
F = ['built_25_mean', 'built_26_mean', 'd_built', 'd_feb', 'built_26_max', 'd_trees', 'd_crops', 'd_bare', 'd_grass', 'd_shrub_and_scrub', 'bare_26_mean', 'crops_25_mean', 'log_area',
     'built_freq_25', 'built_freq_26', 'd_built_freq', 'd_trees_freq', 'd_bare_freq', 'ctx_built_2km',
     'ndvi_26', 'd_ndvi', 'ndbi_26', 'd_ndbi', 'bsi_26', 'd_bsi', 'bright_26', 'd_bright', 'd_swir', 'vv_26', 'd_vv', 'vh_26', 'd_vh']
tr = prep(pd.read_csv(f'{T}/patch_features.csv').merge(pd.read_csv(f'{T}/patch_features_v2.csv'), on='id'))
tr = tr[tr.label != 'UNSURE'].dropna(subset=F); y = tr.label.isin(['NEW', 'CLR']).astype(int).values
oof = pd.read_csv(f'{T}/model_scores.csv')['4_logistic']
thr_keep, thr_high = float(oof.quantile(0.5)), float(oof.quantile(0.7))
m = make_pipeline(StandardScaler(), LogisticRegression(C=0.5, max_iter=2000)).fit(tr[F].values, y)
g = {f['properties']['id']: f['properties'] for f in json.load(open(f'{P}/batch2/patches.geojson'))['features']}
b = pd.read_csv(f'{P}/batch2/features.csv'); b['area_m2'] = b.id.map(lambda i: g[i]['area_m2']); b['village'] = b.id.map(lambda i: g[i]['village'])
b = prep(b); ok = b[F].notna().all(axis=1)
b['score'] = np.nan; b.loc[ok, 'score'] = m.predict_proba(b.loc[ok, F].values)[:, 1]
b['pipeline'] = np.where(b.score >= thr_high, 'HIGH', np.where(b.score >= thr_keep, 'KEEP', 'DROP'))
b.loc[~ok, 'pipeline'] = 'KEEP'      # missing features: keep for checking
b[['id', 'village', 'area_m2', 'score', 'pipeline']].to_csv(f'{P}/batch2/scores.csv', index=False)
json.dump(dict(thr_keep=thr_keep, thr_high=thr_high), open(f'{P}/batch2/thresholds.json', 'w'))
print('thresholds', round(thr_keep, 3), round(thr_high, 3), 'missing features', int((~ok).sum()))
print(b.groupby('village').pipeline.value_counts().unstack(fill_value=0)); print(b.pipeline.value_counts())
