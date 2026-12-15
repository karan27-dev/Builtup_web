"""Precision study on the 412 judged DW-pilot patches. Run with the GIS venv.
Feature sets: (1) DW probabilities only, (2) + DW label frequency, (3) + Sentinel-2 indices, (4) + Sentinel-1 radar.
Models: logistic regression and gradient boosting; leave-one-village-out cross-validation (train 5 villages, predict the 6th),
plus a check on the 100 human-labelled Parakkadavu patches only. Positive = NEW or CLR.
Outputs: threshold_tuning/model_results.csv, model_scores.csv (out-of-fold score per patch), precision_curves.png"""
import pandas as pd, numpy as np, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
O = '/Users/karan/Desktop/Kerala/district_run/ernakulam/dw_pilot/threshold_tuning'
a = pd.read_csv(f'{O}/patch_features.csv'); b = pd.read_csv(f'{O}/patch_features_v2.csv')
d = a.merge(b, on='id'); d = d[d.label != 'UNSURE'].copy(); d['y'] = d.label.isin(['NEW', 'CLR']).astype(int)
CL = ['trees', 'grass', 'crops', 'shrub_and_scrub', 'built', 'bare', 'water']
for c in CL: d[f'd_{c}'] = d[f'{c}_26_mean'] - d[f'{c}_25_mean']
d['d_feb'] = d.built_f26_mean - d.built_f25_mean; d['log_area'] = np.log10(d.area_m2.astype(float))
for k in ('built', 'trees', 'bare', 'crops'): d[f'd_{k}_freq'] = d[f'{k}_freq_26'] - d[f'{k}_freq_25']
for k in ('ndvi', 'ndbi', 'bsi', 'bright', 'swir', 'vv', 'vh'): d[f'd_{k}'] = d[f'{k}_26'] - d[f'{k}_25']
F1 = ['built_25_mean', 'built_26_mean', 'd_built', 'd_feb', 'built_26_max', 'd_trees', 'd_crops', 'd_bare', 'd_grass', 'd_shrub_and_scrub', 'bare_26_mean', 'crops_25_mean', 'log_area']
F2 = F1 + ['built_freq_25', 'built_freq_26', 'd_built_freq', 'd_trees_freq', 'd_bare_freq', 'ctx_built_2km']
F3 = F2 + ['ndvi_26', 'd_ndvi', 'ndbi_26', 'd_ndbi', 'bsi_26', 'd_bsi', 'bright_26', 'd_bright', 'd_swir']
F4 = F3 + ['vv_26', 'd_vv', 'vh_26', 'd_vh']
d = d.dropna(subset=F4)
SETS = {'1 DW probabilities': F1, '2 + DW label frequency': F2, '3 + Sentinel-2 indices': F3, '4 + Sentinel-1 radar': F4}
MODELS = {'logistic': lambda: make_pipeline(StandardScaler(), LogisticRegression(C=0.5, max_iter=2000)),
          'boosting': lambda: HistGradientBoostingClassifier(max_depth=3, learning_rate=0.05, max_iter=200, min_samples_leaf=12)}
vill = d.village.unique()
def auc(y, s):
    r = pd.Series(s).rank().values; n1 = y.sum(); n0 = len(y) - n1; return (r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)
def at_keep(y, s, keep):
    o = np.argsort(-s); k = int(round(keep * len(s))); sel = o[:k]; tp = y[sel].sum(); return tp / k, tp / y.sum()
rows = []; scores = pd.DataFrame({'id': d.id.values, 'village': d.village.values, 'label': d.label.values, 'y': d.y.values, 'source': d.source.values})
for sn, F in SETS.items():
    for mn, mk in MODELS.items():
        s = np.zeros(len(d))
        for v in vill:                                   # leave-one-village-out
            tr, te = (d.village != v).values, (d.village == v).values
            m = mk().fit(d.loc[tr, F].values, d.y.values[tr]); s[te] = m.predict_proba(d.loc[te, F].values)[:, 1]
        y = d.y.values; h = (d.source == 'human').values
        r = dict(features=sn, model=mn, AUC=round(auc(y, s), 3), AUC_human=round(auc(y[h], s[h]), 3))
        for keep in (0.5, 0.3):
            p, rc = at_keep(y, s, keep); ph, rh = at_keep(y[h], s[h], keep)
            r[f'prec_top{int(keep * 100)}'] = round(p, 3); r[f'kept_TP_top{int(keep * 100)}'] = round(rc, 3)
            r[f'prec_top{int(keep * 100)}_human'] = round(ph, 3); r[f'kept_TP_top{int(keep * 100)}_human'] = round(rh, 3)
        rows.append(r); scores[f'{sn[:1]}_{mn}'] = s
R = pd.DataFrame(rows); R.to_csv(f'{O}/model_results.csv', index=False); scores.to_csv(f'{O}/model_scores.csv', index=False)
print(R.to_string(index=False))
# feature importance (logistic, all data, full set)
m = MODELS['logistic']().fit(d[F4].values, d.y.values)
co = pd.Series(m[-1].coef_[0], index=F4).sort_values(key=abs, ascending=False); print('\nlogistic coefficients (standardised):'); print(co.round(2).head(15).to_string())
# precision-vs-kept curves
fig, ax = plt.subplots(figsize=(7, 4.5))
y = d.y.values
for col, lab in [('1_logistic', 'DW probabilities'), ('2_logistic', '+ DW label frequency'), ('3_logistic', '+ Sentinel-2'), ('4_logistic', '+ Sentinel-1 radar')]:
    s = scores[col].values; o = np.argsort(-s); cs = np.cumsum(y[o]); k = np.arange(1, len(s) + 1)
    ax.plot(cs / y.sum(), cs / k, label=lab)
ax.axhline(y.mean(), color='#8a8984', ls='--', lw=0.8); ax.text(0.02, y.mean() + 0.01, f'current rule {y.mean():.0%}', fontsize=8, color='#52514e')
ax.set_xlabel('share of construction patches kept (recall within candidates)'); ax.set_ylabel('precision'); ax.set_ylim(0.2, 1); ax.legend(frameon=False, fontsize=8)
ax.set_title('Precision vs patches kept, leave-one-village-out', loc='left', fontsize=10, fontweight='bold'); ax.spines[['top', 'right']].set_visible(False)
fig.tight_layout(); fig.savefig(f'{O}/precision_curves.png', dpi=170)
