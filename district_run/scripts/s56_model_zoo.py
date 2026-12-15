"""Model comparison for the precision filter, 6 Ernakulam pilot villages (412 judged patches). Run with the GIS venv.
Every model sees the same 32 features (DW, Sentinel-2, Sentinel-1, size) and the same leave-one-village-out folds.
Operating points compared: (a) threshold giving recall 0.80 within candidates, (b) keep top 30 %. Also AUC, average precision,
and the same metrics on the 100 human-labelled Parakkadavu patches only.
Output: dw_pilot/model_zoo/results.csv, oof_scores.csv, pr_curves.png"""
import os, warnings, numpy as np, pandas as pd, matplotlib
warnings.filterwarnings('ignore'); matplotlib.use('Agg')
import matplotlib.pyplot as plt
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier, ExtraTreesClassifier, HistGradientBoostingClassifier, StackingClassifier, AdaBoostClassifier
from sklearn.svm import SVC
from sklearn.neighbors import KNeighborsClassifier
from sklearn.neural_network import MLPClassifier
from sklearn.naive_bayes import GaussianNB
from sklearn.metrics import roc_auc_score, average_precision_score
from xgboost import XGBClassifier
from lightgbm import LGBMClassifier
P = '/Users/karan/Desktop/Kerala/district_run/ernakulam/dw_pilot'; T = f'{P}/threshold_tuning'; O = f'{P}/model_zoo'; os.makedirs(O, exist_ok=True)
d = pd.read_csv(f'{T}/patch_features.csv').merge(pd.read_csv(f'{T}/patch_features_v2.csv'), on='id')
L = pd.read_csv(f'{P}/human_check/final_labels_all_416.csv').set_index('id'); d['label'] = d.id.map(L.final_label); d['source'] = d.id.map(L.label_source)
d = d[d.label != 'UNSURE'].copy(); d['y'] = d.label.isin(['NEW', 'CLR']).astype(int)
for c in ['trees', 'grass', 'crops', 'shrub_and_scrub', 'built', 'bare', 'water']: d[f'd_{c}'] = d[f'{c}_26_mean'] - d[f'{c}_25_mean']
d['d_feb'] = d.built_f26_mean - d.built_f25_mean; d['log_area'] = np.log10(d.area_m2.astype(float))
for k in ('built', 'trees', 'bare', 'crops'): d[f'd_{k}_freq'] = d[f'{k}_freq_26'] - d[f'{k}_freq_25']
for k in ('ndvi', 'ndbi', 'bsi', 'bright', 'swir', 'vv', 'vh'): d[f'd_{k}'] = d[f'{k}_26'] - d[f'{k}_25']
F = ['built_25_mean', 'built_26_mean', 'd_built', 'd_feb', 'built_26_max', 'd_trees', 'd_crops', 'd_bare', 'd_grass', 'd_shrub_and_scrub', 'bare_26_mean', 'crops_25_mean', 'log_area',
     'built_freq_25', 'built_freq_26', 'd_built_freq', 'd_trees_freq', 'd_bare_freq', 'ctx_built_2km',
     'ndvi_26', 'd_ndvi', 'ndbi_26', 'd_ndbi', 'bsi_26', 'd_bsi', 'bright_26', 'd_bright', 'd_swir', 'vv_26', 'd_vv', 'vh_26', 'd_vh']
d = d.dropna(subset=F).reset_index(drop=True); X = d[F].values; y = d.y.values; V = d.village.values; H = (d.source == 'human').values
sc = lambda m: make_pipeline(StandardScaler(), m)
MODELS = {
    'Logistic regression (current)': lambda: sc(LogisticRegression(C=0.5, max_iter=3000)),
    'Logistic L1 (sparse)': lambda: sc(LogisticRegression(C=0.3, penalty='l1', solver='liblinear')),
    'Naive Bayes': lambda: sc(GaussianNB()),
    'k-nearest neighbours': lambda: sc(KNeighborsClassifier(n_neighbors=25, weights='distance')),
    'SVM (RBF kernel)': lambda: sc(SVC(C=1.0, gamma='scale', probability=True, random_state=0)),
    'Random forest': lambda: RandomForestClassifier(n_estimators=600, min_samples_leaf=3, max_features='sqrt', random_state=0, n_jobs=-1),
    'Extra trees': lambda: ExtraTreesClassifier(n_estimators=800, min_samples_leaf=3, max_features='sqrt', random_state=0, n_jobs=-1),
    'AdaBoost': lambda: AdaBoostClassifier(n_estimators=300, learning_rate=0.05, random_state=0),
    'Gradient boosting (sklearn)': lambda: HistGradientBoostingClassifier(max_depth=3, learning_rate=0.05, max_iter=250, min_samples_leaf=12, l2_regularization=1.0),
    'XGBoost': lambda: XGBClassifier(n_estimators=400, max_depth=3, learning_rate=0.03, subsample=0.8, colsample_bytree=0.7, min_child_weight=3, reg_lambda=2, eval_metric='logloss', random_state=0, n_jobs=4),
    'LightGBM': lambda: LGBMClassifier(n_estimators=400, num_leaves=8, learning_rate=0.03, subsample=0.8, subsample_freq=1, colsample_bytree=0.7, min_child_samples=12, reg_lambda=2, random_state=0, verbose=-1),
    'Neural net (MLP)': lambda: sc(MLPClassifier(hidden_layer_sizes=(32, 16), alpha=1e-2, max_iter=3000, early_stopping=True, random_state=0)),
    'Stacking (LR + RF + XGB + SVM)': lambda: StackingClassifier(
        estimators=[('lr', sc(LogisticRegression(C=0.5, max_iter=3000))), ('rf', RandomForestClassifier(n_estimators=400, min_samples_leaf=3, random_state=0, n_jobs=-1)),
                    ('xgb', XGBClassifier(n_estimators=300, max_depth=3, learning_rate=0.03, subsample=0.8, colsample_bytree=0.7, eval_metric='logloss', random_state=0, n_jobs=4)),
                    ('svm', sc(SVC(C=1.0, probability=True, random_state=0)))],
        final_estimator=LogisticRegression(max_iter=2000), cv=5, n_jobs=1)}
def oof(mk):
    s = np.zeros(len(y))
    for v in np.unique(V):
        tr, te = V != v, V == v; m = mk().fit(X[tr], y[tr]); s[te] = m.predict_proba(X[te])[:, 1]
    return s
def at_recall(yy, s, r=0.80):
    o = np.argsort(-s); cs = np.cumsum(yy[o]); k = int(np.searchsorted(cs, np.ceil(r * yy.sum())) + 1)
    tp = int(cs[k - 1]); fp = k - tp; fn = int(yy.sum() - tp); tn = len(yy) - k - fn; return tp, fp, fn, tn
def top(yy, s, q=0.30):
    k = int(round(q * len(s))); o = np.argsort(-s)[:k]; tp = int(yy[o].sum()); return tp, k - tp
rows, S = [], {'id': d.id, 'village': d.village, 'y': y, 'source': d.source}
for name, mk in MODELS.items():
    s = oof(mk); S[name] = s
    tp, fp, fn, tn = at_recall(y, s); pr = tp / (tp + fp); rc = tp / (tp + fn)
    tp3, fp3 = top(y, s)
    htp, hfp, hfn, htn = at_recall(y[H], s[H])
    rows.append(dict(model=name, AUC=round(roc_auc_score(y, s), 3), avg_precision=round(average_precision_score(y, s), 3),
                     TP=tp, FP=fp, FN=fn, TN=tn, precision_at_recall80=round(pr, 3), F1=round(2 * pr * rc / (pr + rc), 3), accuracy=round((tp + tn) / len(y), 3),
                     top30_TP=tp3, top30_FP=fp3, precision_top30=round(tp3 / (tp3 + fp3), 3),
                     human_AUC=round(roc_auc_score(y[H], s[H]), 3), human_precision_at_recall80=round(htp / (htp + hfp), 3), human_FP=hfp))
    print(f"{name:32s} AUC {rows[-1]['AUC']:.3f}  P@R80 {pr:.0%} FP {fp:3d}  top30 P {rows[-1]['precision_top30']:.0%}  human AUC {rows[-1]['human_AUC']:.3f}", flush=True)
# simple average ensemble of the three best by AUC
R = pd.DataFrame(rows).sort_values('AUC', ascending=False)
best3 = [m for m in R.model if not m.startswith('Stacking')][:3]
s = np.mean([pd.Series(S[m]).rank(pct=True).values for m in best3], axis=0); S['Rank-average of top 3'] = s
tp, fp, fn, tn = at_recall(y, s); pr = tp / (tp + fp); rc = tp / (tp + fn); tp3, fp3 = top(y, s); htp, hfp, _, _ = at_recall(y[H], s[H])
rows.append(dict(model=f"Rank-average ({', '.join(b.split(' (')[0] for b in best3)})", AUC=round(roc_auc_score(y, s), 3), avg_precision=round(average_precision_score(y, s), 3), TP=tp, FP=fp, FN=fn, TN=tn,
                 precision_at_recall80=round(pr, 3), F1=round(2 * pr * rc / (pr + rc), 3), accuracy=round((tp + tn) / len(y), 3), top30_TP=tp3, top30_FP=fp3, precision_top30=round(tp3 / (tp3 + fp3), 3),
                 human_AUC=round(roc_auc_score(y[H], s[H]), 3), human_precision_at_recall80=round(htp / (htp + hfp), 3), human_FP=hfp))
R = pd.DataFrame(rows).sort_values('precision_at_recall80', ascending=False); R.to_csv(f'{O}/results.csv', index=False); pd.DataFrame(S).to_csv(f'{O}/oof_scores.csv', index=False)
print(R[['model', 'AUC', 'precision_at_recall80', 'FP', 'precision_top30', 'human_AUC', 'human_precision_at_recall80']].to_string(index=False))
fig, ax = plt.subplots(figsize=(7.5, 5))
for name in list(dict.fromkeys(R.model.head(6).tolist() + ['Logistic regression (current)'])):
    key = name if name in S else 'Rank-average of top 3'
    s = np.asarray(S[key]); o = np.argsort(-s); cs = np.cumsum(y[o]); k = np.arange(1, len(y) + 1)
    ax.plot(cs / y.sum(), cs / k, label=name, lw=2.2 if 'current' in name else 1.3, ls='--' if 'current' in name else '-')
ax.axhline(y.mean(), color='#8a8984', lw=0.8, ls=':'); ax.axvline(0.8, color='#c9c8c3', lw=0.8)
ax.set_xlabel('recall within DW candidates'); ax.set_ylabel('precision'); ax.set_ylim(0.3, 1.0); ax.legend(fontsize=7, frameon=False)
ax.spines[['top', 'right']].set_visible(False); fig.tight_layout(); fig.savefig(f'{O}/pr_curves.png', dpi=170)
