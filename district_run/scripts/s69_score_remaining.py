"""Score G1-G4 patches with L1 logistic trained on all 556 labelled plain patches (412 six-village + 144 batch-2).
Thresholds = 6-village out-of-fold: KEEP >= 0.405, HIGH >= 0.654. GIS venv. Output groups/<G>/scores_L1.csv"""
import warnings, numpy as np, pandas as pd, json, os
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
print('trained on', len(Y))
for G in ('R1','R2','R3','R4','H1','T1','T2','T3','T4','RT1','RT2'):
    d = f'{P}/remaining/{G}'
    if not os.path.exists(f'{d}/features.csv'): print(G, 'not ready'); continue
    gj = {f['properties']['id']: f['properties'] for f in json.load(open(f'{d}/patches.geojson'))['features']}
    x = pd.read_csv(f'{d}/features.csv'); x['area_m2'] = x.id.map(lambda i: gj[i]['area_m2']); x['village'] = x.id.map(lambda i: gj[i]['village']); x = prep(x)
    ok = x[F].notna().all(axis=1); x['score'] = np.nan; x.loc[ok, 'score'] = m.predict_proba(x.loc[ok, F].values)[:, 1]
    x['pipeline'] = np.where(x.score >= TOP, 'TOP', np.where(x.score >= HIGH, 'HIGH', np.where(x.score >= KEEP, 'KEEP', 'DROP'))); x.loc[~ok, 'pipeline'] = 'KEEP'
    x[['id', 'village', 'area_m2', 'score', 'pipeline']].to_csv(f'{d}/scores_L1.csv', index=False)
    print(G, len(x), dict(x.pipeline.value_counts()))
