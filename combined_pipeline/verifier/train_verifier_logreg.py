"""Train + cross-validate the new-construction verifier (gradient boosting) on all labelled patches.

Target: positive = NEW or CLR (visual label on Wayback 2025 vs 2026); negative = NC / VEG / RENO.
CV: grouped by village (no village in both train and test).  Threshold reported at 0.48.
Second model: NEW_BUILTUP vs CLR among positives.
Writes model.pkl, cv_report.txt, cv_predictions.csv.
"""
import csv, json, os, pickle, sys, collections
import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.model_selection import GroupKFold

K = '/Users/karan/Desktop/Kerala'; V = f'{K}/combined_pipeline/verifier'; R = f'{K}/dashboard/backend/runs'; D = f'{K}/district_run'
POS, NEG = {'NEW', 'CLR'}, {'NC', 'VEG', 'RENO'}
THR = 0.48


def read_csv(p):
    return list(csv.DictReader(open(p))) if os.path.exists(p) else []


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return np.nan


# ---------------- assemble labelled rows ----------------
rows = []   # (source, id, village_code, label, featrow)


def add(source, feats_csv, labels):
    F = {r['id']: r for r in read_csv(feats_csv)}
    for pid, lab in labels.items():
        if pid in F and (lab in POS or lab in NEG):
            vc = pid.split('-')[1]
            rows.append((source, pid, vc, lab, F[pid]))


for name, d, lf in (('coastal81', 'coastal_81', 'labels.csv'), ('thrissur10v', 'thrissur_10v', 'labels.csv'), ('thrissur5v', 'thrissur_5v', 'labelsB.csv')):
    add(name, f'{V}/f_{name}.csv', {r['id']: r['label'].strip().upper() for r in read_csv(f'{D}/{d}/{lf}')})
lab = json.load(open(f'{R}/eval/claude_labels_sample.json'))
byjob = collections.defaultdict(dict)
for k, l in lab.items():
    j, pid = k.split('__'); byjob[j][pid] = l
for j, L in byjob.items():
    add('thrissur54', f'{R}/{j}/verifier_features.csv', L)
add('kizhakkambalam_C', f'{R}/20261214-132921-9ad9/verifier_features.csv',
    {r['id']: r['label'].strip().upper() for r in read_csv(f'{R}/20261214-132921-9ad9/bare_check/claude_labels.csv')})

# ---------------- features ----------------
Y = ('2024', '2025', '2026')
IDX = ('bright', 'ndvi', 'ndbi', 'bsi', 'mndwi')


def featurize(r):
    g = lambda k: num(r.get(k))
    f = {'area': g('area_m2'), 'br_A': float(r.get('branch') == 'A'), 'br_B': float(r.get('branch') == 'B'), 'br_C': float(r.get('branch') == 'C')}
    for pre in ('', 'ring_'):
        for i in IDX:
            for y in Y:
                f[f'{pre}{i}_{y}'] = g(f'{pre}{i}_{y}')
            f[f'{pre}d_{i}'] = g(f'{pre}{i}_2026') - g(f'{pre}{i}_2025')
            f[f'{pre}d0_{i}'] = g(f'{pre}{i}_2025') - g(f'{pre}{i}_2024')
        for b in ('vv', 'vh'):
            for y in Y:
                f[f'{pre}{b}_{y}'] = g(f'{pre}{b}_{y}')
            f[f'{pre}d_{b}'] = g(f'{pre}{b}_2026') - g(f'{pre}{b}_2025')
            f[f'{pre}d0_{b}'] = g(f'{pre}{b}_2025') - g(f'{pre}{b}_2024')
        for c in ('built', 'trees', 'crops', 'bare', 'grass', 'flood', 'water'):
            f[f'{pre}dw_{c}_2025'] = g(f'{pre}dw_{c}_2025'); f[f'{pre}dw_{c}_2026'] = g(f'{pre}dw_{c}_2026')
            f[f'{pre}d_dw_{c}'] = g(f'{pre}dw_{c}_2026') - g(f'{pre}dw_{c}_2025')
        f[f'{pre}vh_std_monsoon'] = g(f'{pre}vh_std_monsoon'); f[f'{pre}vv_min_monsoon'] = g(f'{pre}vv_min_monsoon')
        for o in ('presence', 'height', 'count'):
            f[f'{pre}ob23_{o}'] = g(f'{pre}ob23_{o}')
        # monthly persistence (same month, 2026 vs 2025)
        db = [g(f'{pre}bright_2026m{m}') - g(f'{pre}bright_2025m{m}') for m in (1, 2, 3)]
        dn = [g(f'{pre}ndvi_2026m{m}') - g(f'{pre}ndvi_2025m{m}') for m in (1, 2, 3)]
        dv = [g(f'{pre}vv_2026m{m}') - g(f'{pre}vv_2025m{m}') for m in (1, 2, 3)]
        f[f'{pre}pers_bright'] = sum(1 for x in db if x == x and x > 0.015)
        f[f'{pre}pers_ndvi'] = sum(1 for x in dn if x == x and x < -0.05)
        f[f'{pre}pers_vv'] = sum(1 for x in dv if x == x and x > 1.0)
        f[f'{pre}min_db'] = np.nanmin(db) if any(x == x for x in db) else np.nan
        f[f'{pre}min_dv'] = np.nanmin(dv) if any(x == x for x in dv) else np.nan
    # patch minus ring: local contrast of the change (cancels scene-wide shifts / misregistration)
    for k in ('d_bright', 'd_ndvi', 'd_ndbi', 'd_bsi', 'd_vv', 'd_vh', 'd_dw_built', 'd_dw_trees', 'bright_2026', 'ndvi_2026', 'vv_2026', 'dw_built_2026', 'ob23_presence'):
        f[f'loc_{k}'] = f[k] - f[f'ring_{k}']
    return f


if __name__ == '__main__':
    cnt = collections.Counter((s, l) for s, _, _, l, _ in rows)
    print('labelled rows', len(rows)); print(dict(cnt))
    FX = [featurize(r[4]) for r in rows]
    names = list(FX[0].keys())
    X = np.array([[f[n] for n in names] for f in FX], float)
    y = np.array([r[3] in POS for r in rows], int)
    yc = np.array([r[3] == 'CLR' for r in rows], int)
    grp = np.array([r[2] for r in rows])
    br = np.array([r[4].get('branch') for r in rows])
    src = np.array([r[0] for r in rows])

    def model():   # logistic regression (beat gradient boosting in grouped CV: AUC 0.778 vs 0.761)
        from sklearn.pipeline import make_pipeline
        from sklearn.preprocessing import StandardScaler
        from sklearn.impute import SimpleImputer
        from sklearn.linear_model import LogisticRegression
        return make_pipeline(SimpleImputer(strategy='median'), StandardScaler(), LogisticRegression(C=0.3, max_iter=3000))

    oof = np.zeros(len(y)); oofc = np.full(len(y), np.nan)
    for tr, te in GroupKFold(n_splits=5).split(X, y, grp):
        m = model().fit(X[tr], y[tr]); oof[te] = m.predict_proba(X[te])[:, 1]
        p = tr[y[tr] == 1]
        mc = model().fit(X[p], yc[p]); oofc[te] = mc.predict_proba(X[te])[:, 1]

    out = []

    def rep(mask, name):
        m = mask
        n = int(m.sum()); pos = int(y[m].sum())
        if not n:
            return
        line = f'{name:28s} n={n:5d} real={pos:4d} base_prec={pos / n:.2f}'
        for t in (0.3, 0.4, THR, 0.6, 0.7):
            k = m & (oof >= t); tp = int(y[k].sum()); kk = int(k.sum())
            line += f' | t{t:.2f} P={tp / max(kk, 1):.2f} R={tp / max(pos, 1):.2f} kept={kk}'
        out.append(line)

    rep(np.ones(len(y), bool), 'ALL')
    for b in ('A', 'B', 'C'):
        rep(br == b, f'branch {b}')
    for s in sorted(set(src)):
        rep(src == s, f'source {s}')
    pp = y == 1
    acc = np.mean((oofc[pp] >= 0.5) == (yc[pp] == 1))
    out.append(f'NEW vs CLR among real positives: accuracy {acc:.2f} (CLR share {yc[pp].mean():.2f})')
    txt = '\n'.join(out); print(txt)
    open(f'{V}/cv_report.txt', 'w').write(txt + '\n')
    with open(f'{V}/cv_predictions.csv', 'w', newline='') as fh:
        w = csv.writer(fh); w.writerow(['source', 'id', 'village', 'label', 'branch', 'p_new', 'p_clr'])
        for i, r in enumerate(rows):
            w.writerow([r[0], r[1], r[2], r[3], br[i], round(oof[i], 4), round(oofc[i], 4) if oofc[i] == oofc[i] else ''])
    # final models on all data
    m = model().fit(X, y); mc = model().fit(X[pp], yc[pp])
    pickle.dump({'names': names, 'model': m, 'model_clr': mc, 'thr': THR}, open(f'{V}/model.pkl', 'wb'))
    print('saved model.pkl with', len(names), 'features')
