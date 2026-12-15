"""DW only / L1 KEEP+HIGH / L1 HIGH metrics for: 6 pilot villages (out-of-fold), 5 new plain villages, 5 Wayanad villages.
Wayanad: L1 applied to all 636 patches; metrics estimated from the 58 judged sample patches with weights N_stratum / n_stratum
(strata = the earlier pipeline groups used to draw the sample). GIS venv. Output: dw_pilot/all_sets_metrics.csv"""
import warnings, numpy as np, pandas as pd, json
warnings.filterwarnings('ignore')
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
P = '/Users/karan/Desktop/Kerala/district_run/ernakulam/dw_pilot'; T = f'{P}/threshold_tuning'; KEEP, HIGH = 0.405, 0.654
exec(open('/Users/karan/Desktop/Kerala/district_run/scripts/s60_batch2_L1.py').read().split("oof = pd.read_csv")[0].split('"""', 2)[2])   # prep, F, tr, y
m = make_pipeline(StandardScaler(), LogisticRegression(C=0.3, penalty='l1', solver='liblinear')).fit(tr[F].values, y)
def metr(t, s, w=None):
    w = np.ones(len(t)) if w is None else w; out = {}
    for nm, p in (('DW rule only', np.ones(len(t), bool)), ('L1 KEEP + HIGH', s >= KEEP), ('L1 HIGH only', s >= HIGH)):
        tp, fp, fn, tn = (w * (p & t)).sum(), (w * (p & ~t)).sum(), (w * (~p & t)).sum(), (w * (~p & ~t)).sum()
        pr, rc = tp / (tp + fp), tp / (tp + fn)
        out[nm] = dict(kept=round((w * p).sum()), TP=round(tp), FP=round(fp), FN=round(fn), TN=round(tn), precision=round(pr, 3), recall=round(rc, 3), F1=round(2 * pr * rc / (pr + rc), 3), accuracy=round((tp + tn) / w.sum(), 3))
    return out
rows = []
o = pd.read_csv(f'{P}/model_zoo/oof_scores.csv'); r = metr(o.y.values.astype(bool), o['Logistic L1 (sparse)'].values)
rows += [dict(dataset='Ernakulam 6 pilot villages (412)', method=k, **v) for k, v in r.items()]
b = pd.read_csv(f'{P}/batch2/scores_L1.csv').merge(pd.read_csv(f'{P}/batch2/claude_labels.csv'), on='id'); b = b[b.claude_label != 'UNSURE']
r = metr(b.claude_label.isin(['NEW', 'CLR']).values, b.score.values); rows += [dict(dataset='Ernakulam 5 new villages (144)', method=k, **v) for k, v in r.items()]
g = {f['properties']['id']: f['properties'] for f in json.load(open(f'{P}/wayanad/patches.geojson'))['features']}
w = pd.read_csv(f'{P}/wayanad/features.csv'); w['area_m2'] = w.id.map(lambda i: g[i]['area_m2']); w = prep(w); w['score_L1'] = m.predict_proba(w[F].values)[:, 1]
old = pd.read_csv(f'{P}/wayanad/scores.csv')[['id', 'pipeline']]; w = w.merge(old, on='id'); w[['id', 'score_L1']].to_csv(f'{P}/wayanad/scores_L1.csv', index=False)
N = w.pipeline.value_counts(); lab = pd.read_csv(f'{P}/wayanad/claude_labels.csv').merge(w[['id', 'pipeline', 'score_L1']], on='id')
n = lab.pipeline.value_counts(); lab = lab[lab.claude_label != 'UNSURE']; wt = lab.pipeline.map(lambda g_: N[g_] / n[g_]).values
r = metr(lab.claude_label.eq('POS').values, lab.score_L1.values, wt); rows += [dict(dataset='Wayanad 5 hilly villages (636, est.)', method=k, **v) for k, v in r.items()]
print('Wayanad L1 groups:', dict(pd.cut(w.score_L1, [-1, KEEP, HIGH, 2], labels=['DROP', 'KEEP', 'HIGH']).value_counts()))
R = pd.DataFrame(rows); R.to_csv(f'{P}/all_sets_metrics.csv', index=False); print(R.to_string(index=False))
