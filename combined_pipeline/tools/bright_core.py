"""Bright-core test: score a Branch A patch on its brightest 10 m pixels instead of the whole-patch average.
  python bright_core.py sample  -> OUT_DIR/pixel_features_A.csv  (all 32-model inputs per detected pixel, GEE)
  python bright_core.py eval    -> prints whole-patch vs core-K% scores against OUT_DIR/labels.csv
Core = the top K% pixels of the patch by bright_26 (at least 3 px, i.e. the 300 m2 minimum); features = mean over the
core; built_26_max = max over the core; log_area stays the whole patch area (what the model was trained on)."""
import os, sys, csv, json
from concurrent.futures import ThreadPoolExecutor
O = os.environ['OUT_DIR']
PIPE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'pipeline')
sys.path.insert(0, PIPE)


def sample():
    sys.argv = [sys.argv[0], 'dw']
    import ee
    from config import CRS, Y0, Y1, MONTHS
    import p3_features as p3
    CL = p3.CL
    b0 = ee.ImageCollection([p3.mm(Y0, m) for m in MONTHS]).median(); b1 = ee.ImageCollection([p3.mm(Y1, m) for m in MONTHS]).median()
    ctx = p3.DW.filter(p3.win(Y0)).select('built').mean().gte(0.5).focal_mean(1000, 'circle', 'meters').rename('ctx_built_2km')
    img = ee.Image.cat([b0.rename([f'{c}_25_mean' for c in CL]), b1.rename([f'{c}_26_mean' for c in CL]),
                        p3.mm(Y0, 2).select(['built', 'crops', 'trees']).rename(['built_f25_mean', 'crops_f25_mean', 'trees_f25_mean']),
                        p3.mm(Y1, 2).select(['built', 'crops', 'trees']).rename(['built_f26_mean', 'crops_f26_mean', 'trees_f26_mean']),
                        p3.dwfreq(Y0, 25), p3.dwfreq(Y1, 26), p3.s2(Y0, 25), p3.s2(Y1, 26), p3.s1(Y0, 25), p3.s1(Y1, 26), ctx])
    rows = list(csv.DictReader(open(f'{O}/pixels_A.csv')))
    for k, r in enumerate(rows): r['k'] = k
    def chunk(i):
        fc = ee.FeatureCollection([ee.Feature(ee.Geometry.Point([float(r['lon']), float(r['lat'])]), {'k': r['k']}) for r in rows[i:i + 400]])
        import time
        for t in range(8):   # restricted-mode GEE: back off on 'Too Many Requests'
            try: out = img.reduceRegions(fc, ee.Reducer.first(), 10, crs=CRS, tileScale=4).getInfo()['features']; break
            except Exception as e:
                if t == 7: raise
                time.sleep(15 * (t + 1))
        print('pixels', i, '/', len(rows), flush=True); return [f['properties'] for f in out]
    with ThreadPoolExecutor(int(os.environ.get('THREADS', 3))) as ex:
        res = [p for part in ex.map(chunk, range(0, len(rows), 400)) for p in part]
    keys = sorted({k for p in res for k in p} - {'k'})
    with open(f'{O}/pixel_features_A.csv', 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['id', 'lon', 'lat'] + keys)
        for p in sorted(res, key=lambda p: p['k']):
            r = rows[p['k']]; w.writerow([r['id'], r['lon'], r['lat']] + [p.get(k) for k in keys])
    print('wrote', len(res), 'pixel rows')


def core_table(px, area, k):
    import numpy as np, pandas as pd
    out = []
    for pid, g in px.groupby('id'):
        n = max(3, int(np.ceil(len(g) * k))) if k < 1 else len(g)
        c = g.nlargest(n, 'bright_26')
        r = c.drop(columns=['id', 'lon', 'lat']).mean(numeric_only=True)
        r['built_26_max'] = c.built_26_mean.max(); r['id'] = pid; r['area_m2'] = area[pid]; out.append(r)
    return pd.DataFrame(out)


def evaluate():
    import numpy as np, pandas as pd
    from l1_model import prep, score, load
    m = load()
    area = {f['properties']['id']: f['properties']['area_m2'] for f in json.load(open(f'{O}/dw_patches.geojson'))['features']}
    px = pd.read_csv(f'{O}/pixel_features_A.csv').dropna()
    lab = pd.read_csv(f'{O}/labels.csv').set_index('id').label
    base = pd.read_csv(f'{O}/scores_A.csv').set_index('id').score
    S = {'whole patch (now)': base}
    for k in (0.1, 0.2, 0.3, 0.5, 1.0):
        t = prep(core_table(px, area, k)); S[f'core {int(k * 100)}%' if k < 1 else 'pixel mean 100%'] = pd.Series(score(t, m), index=t.id)
    ids = [i for i in base.index if i in lab.index and lab[i] != 'NOIMG' and all(i in s.index for s in S.values())]
    y = lab[ids].isin(['NEW', 'CLR']).values
    print(f'{O.split("/")[-1]}: {len(ids)} judged Branch A patches, {y.sum()} NEW/CLR')
    rows = []
    for name, s in S.items():
        v = s[ids].values
        auc = (np.argsort(np.argsort(v))[y].sum() - y.sum() * (y.sum() + 1) / 2) / (y.sum() * (~y).sum())
        for cut in (0.40, 0.48, 0.50):
            p = v >= cut; tp = (p & y).sum(); fp = (p & ~y).sum(); fn = (~p & y).sum()
            rows.append(dict(score=name, cut=cut, AUC=round(auc, 3), TP=tp, FP=fp, FN=fn, prec=round(tp / max(tp + fp, 1), 2), rec=round(tp / max(tp + fn, 1), 2)))
    r = pd.DataFrame(rows); print(r.to_string(index=False)); r.to_csv(f'{O}/bright_core_eval.csv', index=False)
    fns = [i for i in ids if lab[i] in ('NEW', 'CLR') and base[i] < 0.48]
    print('whole-patch FNs rescued at 0.48:', {n: int(sum(S[n][i] >= 0.48 for i in fns)) for n in S}, 'of', len(fns))
    if 'DW-627897-005' in ids: print('KAD-A-005:', {n: round(float(S[n]['DW-627897-005']), 3) for n in S})



def score_run(k=0.2, cut=0.70):
    """Branch A v4 score: L1 v3 model on the brightest 20% pixels (>= 3 px) -> OUT_DIR/scores_A_core.csv.
    Cut-off 0.70 (chosen on Thrissur 10v + five_v labels: precision 0.60 / recall 0.80 vs 0.62 / 0.72 for the
    whole-patch score at 0.48)."""
    import pandas as pd
    from l1_model import prep, score, load
    area = {f['properties']['id']: f['properties']['area_m2'] for f in json.load(open(f'{O}/dw_patches.geojson'))['features']}
    t = prep(core_table(pd.read_csv(f'{O}/pixel_features_A.csv').dropna(), area, k))
    t['score_core'] = score(t, load()).round(3); t['kept_core'] = t.score_core >= cut
    t[['id', 'score_core', 'kept_core']].to_csv(f'{O}/scores_A_core.csv', index=False)
    print('Branch A core-scored', len(t), 'kept at', cut, int(t.kept_core.sum()))


if __name__ == '__main__':
    {'sample': sample, 'eval': evaluate, 'score': score_run}[sys.argv[1]]()
