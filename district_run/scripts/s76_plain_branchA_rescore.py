"""Branch A (DW rule) on all Ernakulam PLAIN units, re-scored with the exported combined-pipeline model (model_L1.json).
Training units (6 pilot + 5 batch-2) get 5-fold out-of-fold scores (no in-sample scoring); every other unit gets the full model.
Labels/weights: from PDF_Reports/7_DW_Pilot/terrain/Ernakulam_Plain_patches.csv (revised labels; w = N_stratum/n_stratum of the original sample).
Output: ernakulam/combined_plain/branchA_scored.csv"""
import sys, json, glob, warnings, numpy as np, pandas as pd
warnings.filterwarnings('ignore')
sys.path.insert(0, '/Users/karan/Desktop/Kerala/combined_pipeline/pipeline')
from l1_model import F, prep, score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold
P = '/Users/karan/Desktop/Kerala/district_run/ernakulam/dw_pilot'; O = '/Users/karan/Desktop/Kerala/district_run/ernakulam/combined_plain'
G = {f['properties']['id']: f['properties'] for f in json.load(open(f'{O}/dw_patches.geojson'))['features']}
# features of non-training sets
fr = []
for fn in sorted(glob.glob(f'{P}/groups/G*/features.csv') + glob.glob(f'{P}/plain_groups/P*/features.csv') + glob.glob(f'{P}/remaining/*/features.csv')):
    fr.append(pd.read_csv(fn))
X = pd.concat(fr, ignore_index=True); X = X[X.id.isin(G)].drop_duplicates('id')
X['area_m2'] = X.id.map(lambda i: G[i]['area_m2']); X = prep(X); X['score'] = score(X)
# OOF for training units
T = prep(pd.read_csv('/Users/karan/Desktop/Kerala/combined_pipeline/training_data/training_patches.csv'))
lab = T[T.label != 'UNSURE'].dropna(subset=F).reset_index(drop=True); y = lab.label.isin(['NEW', 'CLR']).astype(int).values
lab['score'] = np.nan
for tr, te in StratifiedKFold(5, shuffle=True, random_state=0).split(lab, y):
    m = make_pipeline(StandardScaler(), LogisticRegression(C=0.3, penalty='l1', solver='liblinear')).fit(lab.loc[tr, F].values, y[tr])
    lab.loc[te, 'score'] = m.predict_proba(lab.loc[te, F].values)[:, 1]
rest = T[~T.id.isin(lab.id)].copy(); rest['score'] = score(rest) if len(rest) else []   # UNSURE / missing-feature rows: full model
S = pd.concat([X[['id', 'score']], lab[['id', 'score']], rest[['id', 'score']]]).drop_duplicates('id')
L = pd.read_csv('/Users/karan/Desktop/Kerala/district_run/ernakulam/PDF_Reports/7_DW_Pilot/terrain/Ernakulam_Plain_patches.csv')
L = L.drop(columns=['score', 'grp']).merge(S, on='id', how='left')
L['village_code'] = L.id.map(lambda i: G[i]['village_code']); L['area_m2'] = L.id.map(lambda i: G[i]['area_m2'])
L['training_unit'] = L.set.isin(['Pilot (6 villages)', 'Test A (5 villages)'])
L.to_csv(f'{O}/branchA_scored.csv', index=False)
print(len(L), 'scored', L.score.notna().sum(), 'judged', L.judged.sum(), L.set.value_counts().to_dict())
