"""Branch B (infill) model: separate real NEW / CLR from existing buildings (roof repaint RENO, no change NC).
  python branchB_model.py features  -> training_data/branchB_features.csv (GEE; all labelled Branch B patches)
  python branchB_model.py train     -> model/model_B.json + training_data/branchB_cv.csv (village-held-out CV)
  python branchB_model.py score <OUT_DIR>  -> OUT_DIR/scores_B.csv
Features = the 32 Branch A inputs (DW, S2, S1, context) + Google Open Buildings temporal 2.5D (building presence /
height / count in 2021 and 2023: a roof that was already there in 2023 is an existing building) + the Branch B rule
values (z_bright, d_bright, d_ndvi, d_vh, dw_built_before)."""
import os, sys, csv, json
import numpy as np
from concurrent.futures import ThreadPoolExecutor
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, f'{ROOT}/pipeline')
DR = '/Users/karan/Desktop/Kerala/district_run'
SETS = [  # (name, patches geojson, labels csv, id col, label col)
    ('ernakulam', f'{DR}/ernakulam/combined_plain/infill_patches.geojson', f'{DR}/ernakulam/combined_plain/infill_check/full/claude_labels.csv', 'id', 'claude_label'),
    ('ernakulam2', f'{DR}/ernakulam/combined_plain/infill_patches.geojson', f'{DR}/ernakulam/combined_plain/infill_check/claude_labels.csv', 'id', 'claude_label'),
    ('thrissur_5v', f'{DR}/thrissur_5v/infill_patches.geojson', f'{DR}/thrissur_5v/labelsB.csv', 'id', 'label'),
    ('five_v', f'{DR}/five_v/infill_patches.geojson', f'{DR}/five_v/labels.csv', 'id', 'label'),
    ('thrissur_10v', f'{DR}/thrissur_10v/infill_patches.geojson', f'{DR}/thrissur_10v/labels.csv', 'id', 'label')]
POS, NEG = {'NEW', 'CLR'}, {'RENO', 'NC'}
RULE = ['z_bright', 'd_bright', 'd_ndvi', 'd_vh', 'dw_built_before']


def image():
    sys.argv = [sys.argv[0], 'infill']
    import ee
    from config import Y0, Y1, MONTHS
    import p3_features as p3
    CL = p3.CL
    b0 = ee.ImageCollection([p3.mm(Y0, m) for m in MONTHS]).median(); b1 = ee.ImageCollection([p3.mm(Y1, m) for m in MONTHS]).median()
    ctx = p3.DW.filter(p3.win(Y0)).select('built').mean().gte(0.5).focal_mean(1000, 'circle', 'meters').rename('ctx_built_2km')
    OB = ee.ImageCollection('GOOGLE/Research/open-buildings-temporal/v1')
    ob = lambda y: OB.filter(ee.Filter.eq('inference_time_epoch_s', {2021: 1625036400, 2023: 1688108400}[y])).mosaic() \
        .select(['building_presence', 'building_height', 'building_fractional_count'], [f'ob_pres_{y}', f'ob_h_{y}', f'ob_cnt_{y}'])
    return ee, ee.Image.cat([b0.rename([f'{c}_25' for c in CL]), b1.rename([f'{c}_26' for c in CL]),
                             p3.mm(Y0, 2).select(['built', 'crops', 'trees']).rename(['built_f25', 'crops_f25', 'trees_f25']),
                             p3.mm(Y1, 2).select(['built', 'crops', 'trees']).rename(['built_f26', 'crops_f26', 'trees_f26']),
                             p3.dwfreq(Y0, 25), p3.dwfreq(Y1, 26), p3.s2(Y0, 25), p3.s2(Y1, 26), p3.s1(Y0, 25), p3.s1(Y1, 26), ctx,
                             ob(2021), ob(2023)])


def features():
    ee, img = image()
    from config import CRS
    feats, seen = [], set()
    for name, gj, lf, ic, lc in SETS:
        lab = {r[ic]: r[lc] for r in csv.DictReader(open(lf)) if r[ic].startswith('INF')}
        for f in json.load(open(gj))['features']:
            p = f['properties']; k = (name.rstrip('2'), p['id'])
            if p['id'] in lab and lab[p['id']] in POS | NEG and k not in seen:
                seen.add(k); feats.append((name.rstrip('2'), lab[p['id']], f))
    print('labelled Branch B patches', len(feats))
    red = ee.Reducer.mean().combine(ee.Reducer.max().unweighted(), '', True)
    def chunk(i):
        fc = ee.FeatureCollection([ee.Feature(ee.Geometry(f['geometry']), {'k': i + j}) for j, (_, _, f) in enumerate(feats[i:i + 50])])
        out = img.reduceRegions(fc, red, 10, crs=CRS, tileScale=4).getInfo()['features']
        print('features', i, '/', len(feats), flush=True); return [o['properties'] for o in out]
    with ThreadPoolExecutor(8) as ex:
        res = [p for part in ex.map(chunk, range(0, len(feats), 50)) for p in part]
    rows = []
    for p in res:
        s, lb, f = feats[p['k']]; pr = f['properties']
        r = dict(set=s, id=pr['id'], village=pr['village_code'], label=lb, area_m2=pr['area_m2'], **{c: pr[c] for c in RULE})
        for k, v in p.items():
            if k != 'k': r[k] = v
        rows.append(r)
    keys = list(rows[0]) + sorted({k for r in rows for k in r} - set(rows[0]))
    os.makedirs(f'{ROOT}/training_data', exist_ok=True)
    w = csv.DictWriter(open(f'{ROOT}/training_data/branchB_features.csv', 'w', newline=''), fieldnames=keys); w.writeheader(); w.writerows(rows)
    print('wrote', len(rows))


def prepB(d):
    import pandas as pd
    for c in ['trees', 'grass', 'crops', 'shrub_and_scrub', 'built', 'bare', 'water']:
        d[f'd_{c}'] = d[f'{c}_26_mean'] - d[f'{c}_25_mean']
    d['d_feb'] = d.built_f26_mean - d.built_f25_mean; d['log_area'] = np.log10(d.area_m2.astype(float))
    for k in ('built', 'trees', 'bare', 'crops'): d[f'd_{k}_freq'] = d[f'{k}_freq_26_mean'] - d[f'{k}_freq_25_mean']
    for k in ('ndvi', 'ndbi', 'bsi', 'bright', 'swir', 'vv', 'vh'): d[f'd_{k}2'] = d[f'{k}_26_mean'] - d[f'{k}_25_mean']
    d['bright_max_26'] = d.bright_26_max; d['d_bright_max'] = d.bright_26_max - d.bright_25_max
    d['ob_pres23'] = d.ob_pres_2023_mean; d['ob_pres23_max'] = d.ob_pres_2023_max; d['ob_h23'] = d.ob_h_2023_mean
    d['ob_cnt23'] = d.ob_cnt_2023_mean; d['d_ob_pres'] = d.ob_pres_2023_mean - d.ob_pres_2021_mean
    return d


FB = ['built_25_mean', 'built_26_mean', 'd_built', 'd_feb', 'd_trees', 'd_bare', 'd_crops', 'log_area', 'ctx_built_2km_mean',
      'ndvi_26_mean', 'd_ndvi2', 'ndbi_26_mean', 'd_ndbi2', 'bsi_26_mean', 'd_bsi2', 'bright_26_mean', 'd_bright2', 'bright_max_26',
      'd_bright_max', 'd_swir2', 'vv_26_mean', 'd_vv2', 'vh_26_mean', 'd_vh2', 'd_built_freq', 'd_trees_freq', 'd_bare_freq',
      'ob_pres23', 'ob_pres23_max', 'ob_h23', 'ob_cnt23', 'd_ob_pres', 'z_bright', 'dw_built_before']


def train():
    import pandas as pd
    from sklearn.linear_model import LogisticRegression
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.preprocessing import StandardScaler
    from sklearn.pipeline import make_pipeline
    from sklearn.metrics import roc_auc_score
    d = prepB(pd.read_csv(f'{ROOT}/training_data/branchB_features.csv')).dropna(subset=FB).reset_index(drop=True)
    y = d.label.isin(POS).values.astype(int); X = d[FB].values; g = d.village.values
    print('train rows', len(d), 'NEW/CLR', y.sum(), 'RENO/NC', (1 - y).sum(), 'villages', len(set(g)))
    models = {'logistic L2': lambda: make_pipeline(StandardScaler(), LogisticRegression(C=0.3, max_iter=3000)),
              'logistic L1': lambda: make_pipeline(StandardScaler(), LogisticRegression(C=0.3, l1_ratio=1.0, solver='saga', max_iter=5000)),
              'gradient boost': lambda: HistGradientBoostingClassifier(max_depth=3, learning_rate=0.05, max_iter=300, l2_regularization=1.0)}
    vs = np.array(sorted(set(g))); rng = np.random.default_rng(0); rng.shuffle(vs); folds = np.array_split(vs, 5)
    OOF = {}; rows = []
    for nm, mk in models.items():
        o = np.zeros(len(d))
        for f in folds:
            te = np.isin(g, f); m = mk().fit(X[~te], y[~te]); o[te] = m.predict_proba(X[te])[:, 1]
        OOF[nm] = o
        for cut in (0.4, 0.5, 0.6, 0.7):
            p = o >= cut; tp = (p & (y == 1)).sum(); fp = (p & (y == 0)).sum(); fn = (~p & (y == 1)).sum()
            rows.append(dict(model=nm, AUC=round(roc_auc_score(y, o), 3), cut=cut, kept=int(p.sum()), TP=tp, FP=fp, FN=fn,
                             prec=round(tp / max(tp + fp, 1), 3), rec=round(tp / max(tp + fn, 1), 3)))
    base = dict(model='no model (keep all, now)', AUC=0.5, cut=None, kept=len(y), TP=y.sum(), FP=(1 - y).sum(), FN=0, prec=round(y.mean(), 3), rec=1.0)
    r = pd.DataFrame([base] + rows); print(r.to_string(index=False)); r.to_csv(f'{ROOT}/training_data/branchB_cv.csv', index=False)
    d['oof_l2'] = OOF['logistic L2']; d['oof_gb'] = OOF['gradient boost']
    print('per set AUC (L2 / GB):', {s: (round(roc_auc_score(y[d.set == s], OOF['logistic L2'][d.set == s]), 3),
                                          round(roc_auc_score(y[d.set == s], OOF['gradient boost'][d.set == s]), 3)) for s in d.set.unique()})
    d[['set', 'id', 'label', 'oof_l2', 'oof_gb']].to_csv(f'{ROOT}/training_data/branchB_oof.csv', index=False)
    lr = models['logistic L2']().fit(X, y); sc, cl = lr.named_steps['standardscaler'], lr.named_steps['logisticregression']
    json.dump(dict(features=FB, scaler_mean=sc.mean_.tolist(), scaler_scale=sc.scale_.tolist(), coef=cl.coef_[0].tolist(),
                   intercept=float(cl.intercept_[0]), n_train=int(len(y)), positives=int(y.sum())), open(f'{ROOT}/model/model_B.json', 'w'), indent=1)
    print('top logistic weights:', sorted(zip(FB, np.round(cl.coef_[0], 2)), key=lambda t: -abs(t[1]))[:10])



def score_run():
    """Score OUT_DIR/infill_patches.geojson with model/model_B.json -> OUT_DIR/scores_B.csv (id, bscore, btier)."""
    import time, pandas as pd
    O = sys.argv[2]; ee, img = image()
    from config import CRS
    feats = json.load(open(f'{O}/infill_patches.geojson'))['features']
    red = ee.Reducer.mean().combine(ee.Reducer.max().unweighted(), '', True)
    def chunk(i):
        fc = ee.FeatureCollection([ee.Feature(ee.Geometry(f['geometry']), {'k': i + j}) for j, f in enumerate(feats[i:i + 50])])
        for t in range(8):
            try: return [o['properties'] for o in img.reduceRegions(fc, red, 10, crs=CRS, tileScale=4).getInfo()['features']]
            except Exception:
                if t == 7: raise
                time.sleep(15 * (t + 1))
    with ThreadPoolExecutor(2) as ex:
        res = [p for part in ex.map(chunk, range(0, len(feats), 50)) for p in part]
    rows = []
    for p in res:
        pr = feats[p.pop('k')]['properties']
        rows.append(dict(id=pr['id'], area_m2=pr['area_m2'], **{c: pr[c] for c in RULE}, **p))
    d = prepB(pd.DataFrame(rows)); m = json.load(open(f'{ROOT}/model/model_B.json'))
    X = d[m['features']].values.astype(float); z = (X - np.array(m['scaler_mean'])) / np.array(m['scaler_scale'])
    s = 1 / (1 + np.exp(-(z @ np.array(m['coef']) + m['intercept']))); s[np.isnan(X).any(axis=1)] = np.nan
    d['bscore'] = np.round(s, 3)
    d['btier'] = np.where(np.isnan(s), 'NA', np.where(s >= .6, 'B-TOP', np.where(s >= .5, 'B-HIGH', np.where(s >= .4, 'B-MID', 'B-LOW'))))
    d[['id', 'bscore', 'btier']].to_csv(f'{O}/scores_B.csv', index=False); print('Branch B scored', len(d), d.btier.value_counts().to_dict())


if __name__ == '__main__':
    {'features': features, 'train': train, 'score': score_run}[sys.argv[1]]()
