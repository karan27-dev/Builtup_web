"""p7: verifier features for every candidate patch (all branches, max recall).

Per patch (10 m, mean over the patch) and the same minus a 40 m ring around it:
  S2 Jan-Mar median 2024 / 2025 / 2026: bright, ndvi, ndbi, bsi, mndwi
  S2 monthly Jan, Feb, Mar of 2025 and 2026: bright, ndvi           (persistence)
  S1 Jan-Mar mean 2024 / 2025 / 2026: VV, VH; monthly VV 2025 / 2026 (double bounce, persistence)
  S1 VH std Jun-Nov 2025 (monsoon flooding = paddy), VV min Jun-Nov 2025
  DW Jan-Mar mean 2025 / 2026: built, trees, crops, bare, grass, flooded_vegetation, water
  Open Buildings temporal 2023: presence, height, fractional count
usage:  features(list_of_geojson_features) -> {id: {feature: value}}
CLI:    OUT_DIR=<run dir>  -> OUT_DIR/verifier_features.csv for all candidates in combined/bare patches
        PATCH_FILES=a.geojson,b.geojson OUT_CSV=x.csv -> features for those files
"""
import ee, csv, json, os, sys
from concurrent.futures import ThreadPoolExecutor
from config import *

init()
CSP = ee.ImageCollection('GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED')
DW = ee.ImageCollection('GOOGLE/DYNAMICWORLD/V1')
OBT = ee.ImageCollection('GOOGLE/Research/open-buildings-temporal/v1')
YEARS = (Y0 - 1, Y0, Y1)


def s2(a, b, tag):
    c = (ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED').filterDate(a, b).linkCollection(CSP, ['cs_cdf'])
         .map(lambda i: i.updateMask(i.select('cs_cdf').gte(0.6)))).median()
    x = c.select(['B2', 'B3', 'B4', 'B8', 'B11']).divide(10000)
    br = x.select(['B2', 'B3', 'B4']).reduce(ee.Reducer.mean())
    nd = x.normalizedDifference(['B8', 'B4']); nb = x.normalizedDifference(['B11', 'B8']); mw = x.normalizedDifference(['B3', 'B11'])
    bs = x.expression('((S+R)-(N+B))/((S+R)+(N+B))', {'S': x.select('B11'), 'R': x.select('B4'), 'N': x.select('B8'), 'B': x.select('B2')})
    return ee.Image.cat([br, nd, nb, bs, mw]).rename([f'{k}_{tag}' for k in ('bright', 'ndvi', 'ndbi', 'bsi', 'mndwi')])


def s1(a, b):
    return (ee.ImageCollection('COPERNICUS/S1_GRD').filterDate(a, b).filter(ee.Filter.eq('instrumentMode', 'IW'))
            .filter(ee.Filter.listContains('transmitterReceiverPolarisation', 'VH')).select(['VV', 'VH']))


def stack():
    bands = []
    for y in YEARS:
        bands.append(s2(f'{y}-01-01', f'{y}-04-01', str(y)))
        r = s1(f'{y}-01-01', f'{y}-04-01').mean()
        bands.append(r.rename([f'vv_{y}', f'vh_{y}']))
    for y in (Y0, Y1):
        for m in (1, 2, 3):
            a = ee.Date.fromYMD(y, m, 1); b = a.advance(1, 'month')
            bands.append(s2(a, b, f'{y}m{m}').select([f'bright_{y}m{m}', f'ndvi_{y}m{m}']))
            bands.append(s1(a, b).select('VV').mean().rename(f'vv_{y}m{m}'))
        d = DW.filterDate(f'{y}-01-01', f'{y}-04-01').select(['built', 'trees', 'crops', 'bare', 'grass', 'flooded_vegetation', 'water']).mean()
        bands.append(d.rename([f'dw_{k}_{y}' for k in ('built', 'trees', 'crops', 'bare', 'grass', 'flood', 'water')]))
    mon = s1(f'{Y0}-06-01', f'{Y0}-12-01')
    bands.append(mon.select('VH').reduce(ee.Reducer.stdDev()).rename('vh_std_monsoon'))
    bands.append(mon.select('VV').reduce(ee.Reducer.min()).rename('vv_min_monsoon'))
    ob = OBT.filterDate('2023-01-01', '2024-01-01').mosaic().select(['building_presence', 'building_height', 'building_fractional_count'])
    bands.append(ob.rename(['ob23_presence', 'ob23_height', 'ob23_count']))
    return ee.Image.cat(bands).toFloat()


IMG = None


def _batch(chunk):
    fc = ee.FeatureCollection([ee.Feature(ee.Geometry(f['geometry']), {'pid': f['properties']['id']}) for f in chunk])
    ring = fc.map(lambda f: f.setGeometry(f.geometry().buffer(40, 2).difference(f.geometry(), 2)))
    out = {}
    for tag, col in (('', fc), ('ring_', ring)):
        for attempt in range(4):
            try:
                res = IMG.reduceRegions(col, ee.Reducer.mean(), 10, crs=CRS, tileScale=4).getInfo()['features']
                break
            except Exception as e:
                if attempt == 3:
                    print('batch failed', str(e)[:120], flush=True); res = []
        for r in res:
            p = r['properties']; d = out.setdefault(p['pid'], {})
            for k, v in p.items():
                if k != 'pid':
                    d[tag + k] = v
    return out


def features(feats, threads=4, size=150):
    global IMG
    if IMG is None:
        IMG = stack()
    chunks = [feats[i:i + size] for i in range(0, len(feats), size)]
    res = {}
    with ThreadPoolExecutor(threads) as ex:
        for d in ex.map(_batch, chunks):
            res.update(d)
    return res


def write(path, feats, F):
    keys = sorted({k for d in F.values() for k in d})
    with open(path, 'w', newline='') as fh:
        w = csv.writer(fh); w.writerow(['id', 'area_m2', 'branch'] + keys)
        for f in feats:
            p = f['properties']; d = F.get(p['id'], {})
            br = 'A' if p['id'].startswith('DW') else ('B' if p['id'].startswith('INF') else 'C')
            w.writerow([p['id'], p.get('area_m2'), br] + [d.get(k) for k in keys])


def load(files):
    out, seen = [], set()
    for fn in files:
        if not os.path.exists(fn):
            continue
        for f in json.load(open(fn))['features']:
            i = f['properties']['id']
            if i not in seen and f.get('geometry'):
                seen.add(i); out.append(f)
    return out


if __name__ == '__main__':
    if os.environ.get('PATCH_FILES'):
        feats = load(os.environ['PATCH_FILES'].split(',')); dst = os.environ['OUT_CSV']
    else:
        feats = [f for f in load([os.path.join(OUT, 'combined_patches.geojson'), os.path.join(OUT, 'bare_patches.geojson')])
                 if f['properties'].get('final_class') != 'BARE_REJECTED']
        dst = os.path.join(OUT, 'verifier_features.csv')
    print('candidates', len(feats), flush=True)
    write(dst, feats, features(feats))
    print('wrote', dst, flush=True)
