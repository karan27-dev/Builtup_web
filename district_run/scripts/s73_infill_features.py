"""Infill candidates: same 32 L1 features as the main pipeline.
Old doc: Plain town groups P1-P4 (6 Ernakulam plain census-town units each), set by env GROUP. Step 1 of the pipeline (DW run-3 rule -> candidate patches >= 4 px) and the
per-patch features used by the precision model (same definitions as s46 + s47).
Output: dw_pilot/batch2/patches.geojson, batch2/features.csv"""
import ee, csv, json, os, math
from dr_common import *
init()
D = f'{ROOT}/district_run/ernakulam/dw_pilot'; O = f'{D}/infill'
feats = json.load(open(f'{O}/infill_selected.geojson'))['features']
# ---- features (copied from s46 / s47)
CL = ['water', 'trees', 'grass', 'flooded_vegetation', 'crops', 'shrub_and_scrub', 'built', 'bare']
DW = ee.ImageCollection('GOOGLE/DYNAMICWORLD/V1'); CSP = ee.ImageCollection('GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED')
def mm(y, m): s = ee.Date.fromYMD(y, m, 1); return DW.filterDate(s, s.advance(1, 'month')).select(CL).mean()
b25 = ee.ImageCollection([mm(2025, m) for m in (1, 2, 3)]).median(); b26 = ee.ImageCollection([mm(2026, m) for m in (1, 2, 3)]).median()
def win(y): return ee.Filter.date(f'{y}-01-01', f'{y}-04-01')
def dwfreq(y):
    c = DW.filter(win(y)).select('label'); n = c.count()
    return ee.Image.cat([c.map(lambda i: i.eq(k)).sum().divide(n).rename(f'{nm}_freq_{y % 100}') for k, nm in ((6, 'built'), (1, 'trees'), (7, 'bare'), (4, 'crops'))])
def s2(y):
    c = (ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED').filter(win(y)).linkCollection(CSP, ['cs_cdf']).map(lambda i: i.updateMask(i.select('cs_cdf').gte(0.6)))).median()
    b = c.select(['B2', 'B3', 'B4', 'B8', 'B11']).divide(10000); t = y % 100
    bsi = b.expression('((s+r)-(n+bl))/((s+r)+(n+bl))', {'s': b.select('B11'), 'r': b.select('B4'), 'n': b.select('B8'), 'bl': b.select('B2')})
    return ee.Image.cat([b.normalizedDifference(['B8', 'B4']).rename(f'ndvi_{t}'), b.normalizedDifference(['B11', 'B8']).rename(f'ndbi_{t}'), bsi.rename(f'bsi_{t}'),
                         b.select(['B2', 'B3', 'B4']).reduce(ee.Reducer.mean()).rename(f'bright_{t}'), b.select('B11').rename(f'swir_{t}')])
def s1(y):
    c = (ee.ImageCollection('COPERNICUS/S1_GRD').filter(win(y)).filter(ee.Filter.eq('instrumentMode', 'IW'))
         .filter(ee.Filter.listContains('transmitterReceiverPolarisation', 'VH')).select(['VV', 'VH']))
    return c.mean().rename([f'vv_{y % 100}', f'vh_{y % 100}'])
ctx = DW.filter(win(2025)).select('built').mean().gte(0.5).focal_mean(1000, 'circle', 'meters').rename('ctx_built_2km')
img = ee.Image.cat([b25.rename([f'{c}_25' for c in CL]), b26.rename([f'{c}_26' for c in CL]),
                    mm(2025, 2).select(['built', 'crops', 'trees']).rename(['built_f25', 'crops_f25', 'trees_f25']),
                    mm(2026, 2).select(['built', 'crops', 'trees']).rename(['built_f26', 'crops_f26', 'trees_f26']),
                    dwfreq(2025), dwfreq(2026), s2(2025), s2(2026), s1(2025), s1(2026), ctx])
red = ee.Reducer.mean().combine(ee.Reducer.max().unweighted(), '', True)
fc = ee.FeatureCollection([ee.Feature(ee.Geometry(f['geometry']), {'id': f['properties']['id']}) for f in feats])
res = []
for i in range(0, len(feats), 60):
    res += img.reduceRegions(ee.FeatureCollection(fc.toList(60, i)), red, 10, crs='EPSG:32643', tileScale=4).getInfo()['features']
    print('features', i, flush=True)
rows = []
for f in res:
    p = f['properties']; r = {'id': p['id']}
    for k, v in p.items():
        if k == 'id': continue
        k2 = k.replace('_mean', '') if any(k.startswith(x) for x in ('built_freq', 'trees_freq', 'bare_freq', 'crops_freq', 'ndvi', 'ndbi', 'bsi', 'bright', 'swir', 'vv', 'vh', 'ctx')) else k
        if k2.endswith('_max') and k2 != 'built_26_max': continue
        r[k2] = round(v, 4) if isinstance(v, (int, float)) else v
    rows.append(r)
keys = ['id'] + sorted({k for r in rows for k in r} - {'id'})
w = csv.DictWriter(open(f'{O}/features.csv', 'w'), fieldnames=keys); w.writeheader(); w.writerows(rows)
print('patches', len(feats), 'features', len(rows))
