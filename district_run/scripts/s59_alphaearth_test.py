"""Does AlphaEarth (foundation-model embeddings) beat our hand-made features? Leave-one-village-out on 412 patches. GIS venv."""
import warnings, numpy as np, pandas as pd
warnings.filterwarnings('ignore')
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.decomposition import PCA
from sklearn.metrics import roc_auc_score
from lightgbm import LGBMClassifier
P = '/Users/karan/Desktop/Kerala/district_run/ernakulam/dw_pilot'; T = f'{P}/threshold_tuning'
d = pd.read_csv(f'{T}/patch_features.csv').merge(pd.read_csv(f'{T}/patch_features_v2.csv'), on='id').merge(pd.read_csv(f'{T}/patch_alphaearth.csv'), on='id')
L = pd.read_csv(f'{P}/human_check/final_labels_all_416.csv').set_index('id'); d['label'] = d.id.map(L.final_label); d['source'] = d.id.map(L.label_source)
d = d[d.label != 'UNSURE'].copy(); d['y'] = d.label.isin(['NEW', 'CLR']).astype(int)
for c in ['trees', 'grass', 'crops', 'shrub_and_scrub', 'built', 'bare', 'water']: d[f'd_{c}'] = d[f'{c}_26_mean'] - d[f'{c}_25_mean']
d['d_feb'] = d.built_f26_mean - d.built_f25_mean; d['log_area'] = np.log10(d.area_m2.astype(float))
for k in ('built', 'trees', 'bare', 'crops'): d[f'd_{k}_freq'] = d[f'{k}_freq_26'] - d[f'{k}_freq_25']
for k in ('ndvi', 'ndbi', 'bsi', 'bright', 'swir', 'vv', 'vh'): d[f'd_{k}'] = d[f'{k}_26'] - d[f'{k}_25']
OURS = ['built_25_mean', 'built_26_mean', 'd_built', 'd_feb', 'built_26_max', 'd_trees', 'd_crops', 'd_bare', 'd_grass', 'd_shrub_and_scrub', 'bare_26_mean', 'crops_25_mean', 'log_area',
        'built_freq_25', 'built_freq_26', 'd_built_freq', 'd_trees_freq', 'd_bare_freq', 'ctx_built_2km', 'ndvi_26', 'd_ndvi', 'ndbi_26', 'd_ndbi', 'bsi_26', 'd_bsi', 'bright_26', 'd_bright', 'd_swir', 'vv_26', 'd_vv', 'vh_26', 'd_vh']
A25 = [f'A{i:02d}_25' for i in range(64)]; A24 = [f'A{i:02d}_24' for i in range(64)]
for i in range(64): d[f'dA{i:02d}'] = d[f'A{i:02d}_25'] - d[f'A{i:02d}_24']
DA = [f'dA{i:02d}' for i in range(64)]; COS = ['cos_24_25', 'cos_24_25_min']
d = d.dropna(subset=OURS + A25 + A24).reset_index(drop=True); y = d.y.values; V = d.village.values; H = (d.source == 'human').values
SETS = {'Our features (32)': OURS, 'AlphaEarth 2025 only (64)': A25, 'AlphaEarth change 2024-25 (64+2)': DA + COS,
        'AlphaEarth 2025 + change (130)': A25 + DA + COS, 'Ours + AlphaEarth change (100)': OURS + DA + COS, 'Ours + AlphaEarth all (162)': OURS + A25 + DA + COS}
MODELS = {'L1 logistic': lambda: make_pipeline(StandardScaler(), LogisticRegression(C=0.1, penalty='l1', solver='liblinear')),
          'L2 logistic': lambda: make_pipeline(StandardScaler(), LogisticRegression(C=0.1, max_iter=4000)),
          'Random forest': lambda: RandomForestClassifier(n_estimators=600, min_samples_leaf=3, max_features='sqrt', random_state=0, n_jobs=-1),
          'LightGBM': lambda: LGBMClassifier(n_estimators=400, num_leaves=8, learning_rate=0.03, subsample=0.8, subsample_freq=1, colsample_bytree=0.5, min_child_samples=12, reg_lambda=2, random_state=0, verbose=-1)}
def at_recall(yy, s, r=0.80):
    o = np.argsort(-s); cs = np.cumsum(yy[o]); k = int(np.searchsorted(cs, np.ceil(r * yy.sum())) + 1); tp = int(cs[k - 1]); return tp, k - tp
def at_prec(yy, s, p=0.80):
    o = np.argsort(-s); cs = np.cumsum(yy[o]); k = np.arange(1, len(s) + 1); ok = np.where(cs / k >= p)[0]
    ok = ok[ok >= 9]; return (cs[ok[-1]] / yy.sum(), int(ok[-1] + 1)) if len(ok) else (0.0, 0)
rows = []; best = (0, None)
for sn, F in SETS.items():
    for mn, mk in MODELS.items():
        X = d[F].values; s = np.zeros(len(y))
        for v in np.unique(V):
            tr, te = V != v, V == v; s[te] = mk().fit(X[tr], y[tr]).predict_proba(X[te])[:, 1]
        tp, fp = at_recall(y, s); rc80, k80 = at_prec(y, s)
        r = dict(features=sn, model=mn, AUC=round(roc_auc_score(y, s), 3), human_AUC=round(roc_auc_score(y[H], s[H]), 3), FP_at_recall80=fp, precision_at_recall80=round(tp / (tp + fp), 3),
                 recall_at_precision80=round(rc80, 3), kept_at_precision80=k80)
        rows.append(r); print(r, flush=True)
        if r['AUC'] > best[0]: best = (r['AUC'], s, sn, mn)
R = pd.DataFrame(rows).sort_values('precision_at_recall80', ascending=False); R.to_csv(f'{P}/model_zoo/alphaearth_results.csv', index=False)
pd.DataFrame({'id': d.id, 'y': y, 'score': best[1]}).to_csv(f'{P}/model_zoo/alphaearth_best_oof.csv', index=False)
print(R.to_string(index=False)); print('best', best[2], best[3])
