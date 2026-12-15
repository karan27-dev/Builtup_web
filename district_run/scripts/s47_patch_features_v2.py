"""Extra per-patch features for the 416 labelled DW-pilot patches (precision study).
DW label frequency (share of clear looks where top class = built / trees / bare), Jan-Mar 2025 and 2026
Sentinel-2 Jan-Mar median (cs_cdf >= 0.6): NDVI, NDBI, BSI, brightness, SWIR1, 2025 and 2026
Sentinel-1 IW Jan-Mar mean VV, VH (dB), 2025 and 2026; plus 2 km neighbourhood built share 2025 (context)
Output: dw_pilot/threshold_tuning/patch_features_v2.csv"""
import ee, csv, json
from dr_common import *
init()
D = f'{ROOT}/district_run/ernakulam/dw_pilot'; O = f'{D}/threshold_tuning'
DW = ee.ImageCollection('GOOGLE/DYNAMICWORLD/V1'); CSP = ee.ImageCollection('GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED')
def win(y): return ee.Filter.date(f'{y}-01-01', f'{y}-04-01')
def dwfreq(y):
    c = DW.filter(win(y)).select('label')
    n = c.count()
    return ee.Image.cat([c.map(lambda i: i.eq(k)).sum().divide(n).rename(f'{nm}_freq_{y % 100}') for k, nm in ((6, 'built'), (1, 'trees'), (7, 'bare'), (4, 'crops'))])
def s2(y):
    c = (ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED').filter(win(y)).linkCollection(CSP, ['cs_cdf'])
         .map(lambda i: i.updateMask(i.select('cs_cdf').gte(0.6)))).median()
    b = c.select(['B2', 'B3', 'B4', 'B8', 'B11']).divide(10000)
    ndvi = b.normalizedDifference(['B8', 'B4']); ndbi = b.normalizedDifference(['B11', 'B8'])
    bsi = b.expression('((s+r)-(n+bl))/((s+r)+(n+bl))', {'s': b.select('B11'), 'r': b.select('B4'), 'n': b.select('B8'), 'bl': b.select('B2')})
    bright = b.select(['B2', 'B3', 'B4']).reduce(ee.Reducer.mean())
    t = y % 100
    return ee.Image.cat([ndvi.rename(f'ndvi_{t}'), ndbi.rename(f'ndbi_{t}'), bsi.rename(f'bsi_{t}'), bright.rename(f'bright_{t}'), b.select('B11').rename(f'swir_{t}')])
def s1(y):
    c = (ee.ImageCollection('COPERNICUS/S1_GRD').filter(win(y)).filter(ee.Filter.eq('instrumentMode', 'IW'))
         .filter(ee.Filter.listContains('transmitterReceiverPolarisation', 'VH')).select(['VV', 'VH']))
    return c.mean().rename([f'vv_{y % 100}', f'vh_{y % 100}'])
ctx = DW.filter(win(2025)).select('built').mean().gte(0.5).focal_mean(1000, 'circle', 'meters').rename('ctx_built_2km')
img = ee.Image.cat([dwfreq(2025), dwfreq(2026), s2(2025), s2(2026), s1(2025), s1(2026), ctx])
G = json.load(open(f'{D}/final/patches_all.geojson'))['features']
fc = ee.FeatureCollection([ee.Feature(ee.Geometry(f['geometry']), {'id': f['properties']['id']}) for f in G])
res = []
for i in range(0, len(G), 100):
    res += img.reduceRegions(ee.FeatureCollection(fc.toList(100, i)), ee.Reducer.mean(), 10, crs='EPSG:32643', tileScale=4).getInfo()['features']
    print(i, flush=True)
rows = [dict(id=f['properties']['id'], **{k: (round(v, 4) if isinstance(v, float) else v) for k, v in f['properties'].items() if k != 'id'}) for f in res]
keys = ['id'] + sorted({k for r in rows for k in r} - {'id'})
w = csv.DictWriter(open(f'{O}/patch_features_v2.csv', 'w'), fieldnames=keys); w.writeheader(); w.writerows(rows)
print('rows', len(rows))
