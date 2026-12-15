"""Steps 1, 4–8: per-pixel base layers for one district, exported as a GEE image asset.
Bands: d_<sig> (season 2026 − 2025), sd_<sig> (sample SD of the 3 baseline year-to-year changes),
p25/p26 (DW built), unstable, built_exist, water, coconut, steep, quarry, radar_ok, tclass."""
import sys, csv, json, ee
from dr_common import *
from dr_lib import *
init()
DIST = sys.argv[1] if len(sys.argv) > 1 else 'Ernakulam'
dl = DIST.lower()
V = ee.FeatureCollection(f'{ASSETS}/villages_{dl}')
region = V.geometry().bounds()
M = season_months()
print('season months', M)

# Step 1: terrain class per village (median slope)
vt = ee.Image.cat(SLOPE.rename('slope'), DEM.rename('elev')).reduceRegions(V, ee.Reducer.median(), 30, tileScale=4)
rows = []
for f in vt.getInfo()['features']:
    p = f['properties']; s = p['slope']
    p['terrain'] = 'plain' if s < 5 else ('hilly' if s >= 10 else 'rolling')
    rows.append({k: p[k] for k in ['VILLAGE_CODE', 'VILLAGE_NAME', 'TALUK', 'AREA_KM2', 'NAMED', 'slope', 'elev', 'terrain']})
w = csv.DictWriter(open(f'{ROOT}/district_run/{dl}/village_terrain.csv', 'w'), fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
cls = {'plain': 0, 'rolling': 1, 'hilly': 2}
tfc = ee.FeatureCollection([ee.Feature(None, {'c': r['VILLAGE_CODE'], 't': cls[r['terrain']]}) for r in rows])
tclass = V.map(lambda f: f.set('t', tfc.filter(ee.Filter.eq('c', f.get('VILLAGE_CODE'))).first().get('t'))) \
          .reduceToImage(['t'], ee.Reducer.first()).rename('tclass')
inside = ee.Image(0).paint(V, 1).eq(1)

# Steps 4–5: season composites and six signals
S = {y: season_stack(region, y, M) for y in range(2021, 2027)}
rok = radar_valid()
d = S[2026].subtract(S[2025]).select(SIG)
diffs = ee.ImageCollection([S[2022].subtract(S[2021]).select(SIG), S[2023].subtract(S[2022]).select(SIG),
                            S[2024].subtract(S[2023]).select(SIG)])
sd = diffs.reduce(ee.Reducer.sampleStdDev()).rename(SIG)

# Step 7: baseline persistence — already built, seasonally unstable
mb = month_list(2023, 1, 2024, 12)
pm = ee.ImageCollection([monthly(region, ym, 'p') for ym in mb])
built_dw = pm.map(lambda i: i.gte(0.5)).sum().divide(pm.count()).gte(0.75)
ob = ee.FeatureCollection('GOOGLE/Research/open-buildings/v3/polygons').filterBounds(region).filter(ee.Filter.gte('confidence', 0.75))
built_ob = ee.Image(0).paint(ob, 1).eq(1)
built_exist = built_dw.Or(built_ob).rename('built_exist')

base_months = month_list(2020, 12, 2024, 3)
def jumps(kind, rise, tol, sign):
    xs = [monthly(region, ym, kind) for ym in base_months]
    cnt = ee.Image(0)
    for t in range(1, len(xs) - 3):
        jump = xs[t].subtract(xs[t - 1]).multiply(sign).gt(rise)
        back = ee.ImageCollection([xs[t + k].subtract(xs[t - 1]).abs() for k in (1, 2, 3)]).min().lt(tol)
        cnt = cnt.add(jump.And(back).unmask(0))
    return cnt
unstable = jumps('vv', 3.0, 1.0, 1).add(jumps('p', 0.25, 0.10, 1)).add(jumps('ndvi', 0.20, 0.07, -1)).gte(2).rename('unstable')

# Step 8: masks
jrc = ee.Image('JRC/GSW1_4/GlobalSurfaceWater').select('occurrence').unmask(0).gte(50)
dwwater = dw_col(region, ee.Filter.date('2020-12-01', '2024-04-01')).select('label').map(lambda i: i.eq(0)).mean().gt(0.5)
water = jrc.Or(dwwater).rename('water')
coco = ee.Image(1)
for y in range(2021, 2025):
    coco = coco.And(S[y].select('trees').gte(0.6)).And(S[y].select('ndvi').gte(0.6)).And(S[y].select('vh').gte(-15))
coconut = coco.And(coco.connectedPixelCount(100, True).gte(100)).rename('coconut')   # stands ≥ 1 ha only
steep = SLOPE.gt(30).rename('steep')
try:
    q = json.load(open(f'{ROOT}/district_run/{dl}/osm_quarries.json'))['elements']
except Exception:
    q = []   # Overpass unavailable → rely on the Dynamic World proxy below
qf = []
for e in q:
    if e.get('type') == 'way' and e.get('geometry') and len(e['geometry']) > 3:
        qf.append(ee.Feature(ee.Geometry.Polygon([[[p['lon'], p['lat']] for p in e['geometry']]])))
# proxy for quarries/mines: bare ground dominant through the whole baseline (Dec 2020–Mar 2024)
bare_base = dw_col(region, ee.Filter.date('2020-12-01', '2024-04-01')).select('bare').mean().gte(0.4)
quarry = ((ee.Image(0).paint(ee.FeatureCollection(qf), 1).eq(1) if qf else ee.Image(0)).Or(bare_base)).rename('quarry')
print('quarries', len(qf))

out = ee.Image.cat(
    d.rename([f'd_{s}' for s in SIG]), sd.rename([f'sd_{s}' for s in SIG]),
    S[2025].select('p').rename('p25'), S[2026].select('p').rename('p26'),
    S[2025].select('ndvi').rename('ndvi25'), S[2026].select('ndvi').rename('ndvi26'),
    unstable.byte(), built_exist.byte(), water.byte(), coconut.byte(), steep.byte(), quarry.byte(),
    rok.byte(), tclass.byte()
).updateMask(inside).float()
t = ee.batch.Export.image.toAsset(image=out, description=f'{dl}_base', assetId=f'{ASSETS}/{dl}_base',
                                  region=region, scale=10, crs='EPSG:32643', maxPixels=1e11,
                                  pyramidingPolicy={'.default': 'mean'})
import os
if os.environ.get('DRY'): print('dry ok'); raise SystemExit
t.start(); print('started', t.id)
