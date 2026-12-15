"""Score infill candidates with the same L1 logistic (trained on 556 plain patches). GIS venv. Output dw_pilot/infill/scores_L1.csv"""
import warnings, numpy as np, pandas as pd, json
warnings.filterwarnings('ignore')
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
P = '/Users/karan/Desktop/Kerala/district_run/ernakulam/dw_pilot'; T = f'{P}/threshold_tuning'; KEEP, HIGH, TOP = 0.40, 0.50, 0.65
exec(open('/Users/karan/Desktop/Kerala/district_run/scripts/s60_batch2_L1.py').read().split("oof = pd.read_csv")[0].split('"""', 2)[2])
g2 = {f['properties']['id']: f['properties'] for f in json.load(open(f'{P}/batch2/patches.geojson'))['features']}
b = pd.read_csv(f'{P}/batch2/features.csv'); b['area_m2'] = b.id.map(lambda i: g2[i]['area_m2']); b = prep(b)
c = pd.read_csv(f'{P}/batch2/claude_labels.csv').set_index('id'); b['label'] = b.id.map(c.claude_label); b = b[b.label != 'UNSURE']
X = np.vstack([tr[F].values, b[F].values]); Y = np.concatenate([y, b.label.isin(['NEW', 'CLR']).astype(int).values])
m = make_pipeline(StandardScaler(), LogisticRegression(C=0.3, penalty='l1', solver='liblinear')).fit(X, Y)
d = f'{P}/infill'
gj = {f['properties']['id']: f['properties'] for f in json.load(open(f'{d}/infill_selected.geojson'))['features']}
x = pd.read_csv(f'{d}/features.csv'); x['area_m2'] = x.id.map(lambda i: gj[i]['area_m2']); x['village'] = x.id.map(lambda i: gj[i]['village']); x = prep(x)
ok = x[F].notna().all(axis=1); x['score'] = np.nan; x.loc[ok, 'score'] = m.predict_proba(x.loc[ok, F].values)[:, 1]
x['tier'] = np.where(x.score >= TOP, 'TOP', np.where(x.score >= HIGH, 'HIGH', np.where(x.score >= KEEP, 'KEEP', 'DROP'))); x.loc[~ok, 'tier'] = 'NA'
x[['id', 'village', 'area_m2', 'score', 'tier']].to_csv(f'{d}/scores_L1.csv', index=False)
print(len(x), 'missing features', (~ok).sum(), dict(x.tier.value_counts()))
