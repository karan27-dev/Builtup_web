"""300 m2 cells: split every Branch A / Branch B patch into square cells of 300 m2 (side 17.3205 m) on a fixed
UTM 43N grid (cell i,j = floor(E/s), floor(N/s)), keeping cells that hold >= 1 detected 10 m pixel.

usage (OUT_DIR env):
  python cells_300.py make      -> OUT_DIR/cells.geojson  (then: python pipeline/p3_features.py cells)
  python cells_300.py predict   -> OUT_DIR/cells_pred.csv
Prediction per cell:
  Branch A: L1 v3 score on the cell's own features (log_area = parent patch area, as the model was trained on patches);
            construction if score >= CUTOFF (default 0.48)
  Branch B: cell passes the Branch B five checks on its own means (d_bright >= 0.04, bright_26 >= 0.10,
            d_ndvi <= -0.05, d_vh >= 0)
  NEW vs CLR for predicted construction: d_bsi <= 0.118 -> NEW, else CLR  (best single split on 238 labelled
            Ernakulam NEW/CLR patches, balanced accuracy 0.81; bare soil jumping = cleared site)"""
import os, sys, csv, json, math
O = os.environ['OUT_DIR']; S = math.sqrt(300.0)
K0, A, E2 = 0.9996, 6378137.0, 0.00669438; EP = E2 / (1 - E2); L0 = math.radians(75)


def to_utm(lat, lon):
    f = math.radians(lat); N = A / math.sqrt(1 - E2 * math.sin(f) ** 2); T = math.tan(f) ** 2; C = EP * math.cos(f) ** 2
    a = math.cos(f) * (math.radians(lon) - L0)
    M = A * ((1 - E2 / 4 - 3 * E2 ** 2 / 64 - 5 * E2 ** 3 / 256) * f - (3 * E2 / 8 + 3 * E2 ** 2 / 32 + 45 * E2 ** 3 / 1024) * math.sin(2 * f)
             + (15 * E2 ** 2 / 256 + 45 * E2 ** 3 / 1024) * math.sin(4 * f) - (35 * E2 ** 3 / 3072) * math.sin(6 * f))
    e = K0 * N * (a + (1 - T + C) * a ** 3 / 6 + (5 - 18 * T + T * T + 72 * C - 58 * EP) * a ** 5 / 120) + 500000
    n = K0 * (M + N * math.tan(f) * (a * a / 2 + (5 - T + 9 * C + 4 * C * C) * a ** 4 / 24 + (61 - 58 * T + T * T + 600 * C - 330 * EP) * a ** 6 / 720))
    return e, n


def from_utm(e, n):
    x = e - 500000; mu = n / K0 / (A * (1 - E2 / 4 - 3 * E2 ** 2 / 64 - 5 * E2 ** 3 / 256)); e1 = (1 - math.sqrt(1 - E2)) / (1 + math.sqrt(1 - E2))
    f1 = mu + (3 * e1 / 2 - 27 * e1 ** 3 / 32) * math.sin(2 * mu) + (21 * e1 ** 2 / 16 - 55 * e1 ** 4 / 32) * math.sin(4 * mu) + (151 * e1 ** 3 / 96) * math.sin(6 * mu)
    N1 = A / math.sqrt(1 - E2 * math.sin(f1) ** 2); T1 = math.tan(f1) ** 2; C1 = EP * math.cos(f1) ** 2
    R1 = A * (1 - E2) / (1 - E2 * math.sin(f1) ** 2) ** 1.5; D = x / (N1 * K0)
    lat = f1 - (N1 * math.tan(f1) / R1) * (D * D / 2 - (5 + 3 * T1 + 10 * C1 - 4 * C1 * C1 - 9 * EP) * D ** 4 / 24 + (61 + 90 * T1 + 298 * C1 + 45 * T1 * T1 - 252 * EP - 3 * C1 * C1) * D ** 6 / 720)
    lon = L0 + (D - (1 + 2 * T1 + C1) * D ** 3 / 6 + (5 - 2 * C1 + 28 * T1 - 3 * C1 * C1 + 8 * EP + 24 * T1 * T1) * D ** 5 / 120) / math.cos(f1)
    return math.degrees(lat), math.degrees(lon)


def make():
    P = {}
    for gj, br in (('dw_patches.geojson', 'A'), ('infill_patches.geojson', 'B')):
        for f in json.load(open(f'{O}/{gj}'))['features']: P[f['properties']['id']] = (br, f['properties'])
    cells = {}
    for br in 'AB':
        for r in csv.DictReader(open(f'{O}/pixels_{br}.csv')):
            e, n = to_utm(float(r['lat']), float(r['lon'])); k = (r['id'], int(e // S), int(n // S))
            cells[k] = cells.get(k, 0) + 1
    feats = []
    for (pid, i, j), npx in sorted(cells.items()):
        br, pr = P[pid]; e0, n0 = i * S, j * S
        ring = [from_utm(e0, n0), from_utm(e0 + S, n0), from_utm(e0 + S, n0 + S), from_utm(e0, n0 + S), from_utm(e0, n0)]
        feats.append({'type': 'Feature', 'geometry': {'type': 'Polygon', 'coordinates': [[[lo, la] for la, lo in ring]]},
                      'properties': {'id': f'{pid}|{i}|{j}', 'patch_id': pid, 'branch': br, 'village_code': pr['village_code'],
                                     'i': i, 'j': j, 'npx': npx, 'patch_area_m2': pr['area_m2']}})
    json.dump({'type': 'FeatureCollection', 'features': feats}, open(f'{O}/cells.geojson', 'w'))
    print('cells', len(feats), 'from patches', len({f['properties']['patch_id'] for f in feats}))


def predict():
    import pandas as pd
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'pipeline'))
    from l1_model import prep, score, load
    cut = float(os.environ.get('CUTOFF', 0.48))
    C = pd.DataFrame([f['properties'] for f in json.load(open(f'{O}/cells.geojson'))['features']])
    F = pd.read_csv(f'{O}/cells_features.csv').merge(C, on='id')
    F['area_m2'] = F.patch_area_m2
    F = prep(F); F['score'] = score(F, load())
    ruleB = (F.d_bright >= 0.04) & (F.bright_26 >= 0.10) & (F.d_ndvi <= -0.05) & (F.d_vh >= 0)
    F['cons'] = ((F.branch == 'A') & (F.score >= cut)) | ((F.branch == 'B') & ruleB)
    F['pred'] = 'NOT'; F.loc[F.cons & (F.d_bsi <= 0.118), 'pred'] = 'NEW'; F.loc[F.cons & (F.d_bsi > 0.118), 'pred'] = 'CLR'
    F.loc[F.branch == 'B', 'score'] = float('nan')
    out = F[['id', 'patch_id', 'branch', 'village_code', 'i', 'j', 'npx', 'score', 'd_bsi', 'd_bright', 'bright_26', 'd_ndvi', 'd_vh', 'pred']].round(4)
    out.to_csv(f'{O}/cells_pred.csv', index=False)
    print(out.groupby(['branch', 'pred']).size())


if __name__ == '__main__':
    {'make': make, 'predict': predict}[sys.argv[1]]()
