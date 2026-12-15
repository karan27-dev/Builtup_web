"""Apply the L1 logistic filter (trained on all 412 labelled patches of the 6 villages) to the 5 batch-2 villages.
Thresholds fixed from the 6-village out-of-fold scores: lead = keeps 80 % of construction, HIGH = top 25 %. GIS venv."""
import warnings, numpy as np, pandas as pd, json
warnings.filterwarnings('ignore')
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
P = '/Users/karan/Desktop/Kerala/district_run/ernakulam/dw_pilot'; T = f'{P}/threshold_tuning'
def prep(d):
    for c in ['trees', 'grass', 'crops', 'shrub_and_scrub', 'built', 'bare', 'water']: d[f'd_{c}'] = d[f'{c}_26_mean'] - d[f'{c}_25_mean']
    d['d_feb'] = d.built_f26_mean - d.built_f25_mean; d['log_area'] = np.log10(d.area_m2.astype(float))
    for k in ('built', 'trees', 'bare', 'crops'): d[f'd_{k}_freq'] = d[f'{k}_freq_26'] - d[f'{k}_freq_25']
    for k in ('ndvi', 'ndbi', 'bsi', 'bright', 'swir', 'vv', 'vh'): d[f'd_{k}'] = d[f'{k}_26'] - d[f'{k}_25']
    return d
F = ['built_25_mean', 'built_26_mean', 'd_built', 'd_feb', 'built_26_max', 'd_trees', 'd_crops', 'd_bare', 'd_grass', 'd_shrub_and_scrub', 'bare_26_mean', 'crops_25_mean', 'log_area',
     'built_freq_25', 'built_freq_26', 'd_built_freq', 'd_trees_freq', 'd_bare_freq', 'ctx_built_2km', 'ndvi_26', 'd_ndvi', 'ndbi_26', 'd_ndbi', 'bsi_26', 'd_bsi', 'bright_26', 'd_bright', 'd_swir', 'vv_26', 'd_vv', 'vh_26', 'd_vh']
tr = prep(pd.read_csv(f'{T}/patch_features.csv').merge(pd.read_csv(f'{T}/patch_features_v2.csv'), on='id'))
L = pd.read_csv(f'{P}/human_check/final_labels_all_416.csv').set_index('id'); tr['label'] = tr.id.map(L.final_label)
tr = tr[tr.label != 'UNSURE'].dropna(subset=F); y = tr.label.isin(['NEW', 'CLR']).astype(int).values
oof = pd.read_csv(f'{P}/model_zoo/oof_scores.csv'); s = oof['Logistic L1 (sparse)'].values; yo = oof.y.values
o = np.argsort(-s); cs = np.cumsum(yo[o]); thr_keep = float(s[o][int(np.searchsorted(cs, np.ceil(0.8 * yo.sum())))]); thr_high = float(np.quantile(s, 0.75))
m = make_pipeline(StandardScaler(), LogisticRegression(C=0.3, penalty='l1', solver='liblinear')).fit(tr[F].values, y)
g = {f['properties']['id']: f['properties'] for f in json.load(open(f'{P}/batch2/patches.geojson'))['features']}
b = pd.read_csv(f'{P}/batch2/features.csv'); b['area_m2'] = b.id.map(lambda i: g[i]['area_m2']); b['village'] = b.id.map(lambda i: g[i]['village'])
b = prep(b); b['score'] = m.predict_proba(b[F].values)[:, 1]
b['pipeline'] = np.where(b.score >= thr_high, 'HIGH', np.where(b.score >= thr_keep, 'KEEP', 'DROP'))
b[['id', 'village', 'area_m2', 'score', 'pipeline']].to_csv(f'{P}/batch2/scores_L1.csv', index=False)
c = pd.read_csv(f'{P}/batch2/claude_labels.csv'); b = b.merge(c, on='id'); J = b[b.claude_label != 'UNSURE']; t = J.claude_label.isin(['NEW', 'CLR']).values
def cm(p):
    tp, fp, fn, tn = int((p & t).sum()), int((p & ~t).sum()), int((~p & t).sum()), int((~p & ~t).sum()); pr = tp / (tp + fp); rc = tp / (tp + fn)
    return dict(kept=int(p.sum()), TP=tp, FP=fp, FN=fn, TN=tn, P=round(pr, 3), R=round(rc, 3), F1=round(2 * pr * rc / (pr + rc), 3), A=round((tp + tn) / len(t), 3))
print('thresholds', round(thr_keep, 3), round(thr_high, 3))
for nm, p in [('DW only', np.ones(len(t), bool)), ('L1 lead (KEEP+HIGH)', (J.pipeline != 'DROP').values), ('L1 HIGH', (J.pipeline == 'HIGH').values)]: print(nm, cm(p))
old = pd.read_csv(f'{P}/batch2/scores.csv').merge(c, on='id'); old = old[old.claude_label != 'UNSURE']
for nm, p in [('old LR KEEP+HIGH', (old.pipeline != 'DROP').values), ('old LR HIGH', (old.pipeline == 'HIGH').values)]: print(nm, cm(p))
