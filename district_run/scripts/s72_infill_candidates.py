"""MISSED built-up (infill) branch, pilot 6 villages. Does NOT touch any existing output.
Looks only OUTSIDE the existing DW-rule patches (final/patches_all.geojson, buffered 20 m) for pixels where a new roof/building
appeared 2025 -> 2026 according to Sentinel-2 / Sentinel-1 (Dynamic World is not used for detection because it is already
saturated (~0.6-0.7 built) in dense village pixels):
  z_bright  = (d_bright - village median) / village robust sd   >= 2.5     d_bright = Jan-Mar 2026 median - Jan-Mar 2025 median (B2,B3,B4 mean)
  persist   : same-month brightness rise above village 95th pct in >= 2 of Jan/Feb/Mar
  support   : d_ndvi <= -0.05  OR  z_vh >= 1.5   (vegetation lost or radar up)
  masks     : DW water 2025 < 0.5, not already very bright in 2025 (bright_25 < 0.14)
  objects   : connected >= 2 px (200 m2)
Output: dw_pilot/infill/candidates.geojson, counts.csv"""
import ee, csv, json, os
from dr_common import *
init()
D = f'{ROOT}/district_run/ernakulam/dw_pilot'; O = f'{D}/infill'; os.makedirs(O, exist_ok=True)
VIL = {627965: ('Karukutty', 'KRK'), 627964: ('Parakkadavu', 'PKD'), 627981: ('Kunnukara', 'KNK'), 627951: ('Kizhakkambalam', 'KZB'),
       627966: ('Mookkannoor', 'MKN'), 627995: ('Edavanakkad', 'EDV')}
V = ee.FeatureCollection(f'{ASSETS}/villages_ernakulam')
OLD = ee.FeatureCollection([ee.Feature(ee.Geometry(f['geometry'])) for f in json.load(open(f'{D}/final/patches_all.geojson'))['features']])
oldmask = ee.Image(0).paint(OLD.map(lambda f: f.buffer(20)), 1).eq(0)          # 1 = outside existing patches
CSP = ee.ImageCollection('GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED'); DW = ee.ImageCollection('GOOGLE/DYNAMICWORLD/V1')
def s2(a, b):
    c = (ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED').filterDate(a, b).linkCollection(CSP, ['cs_cdf'])
         .map(lambda i: i.updateMask(i.select('cs_cdf').gte(0.6)))).median()
    x = c.select(['B2', 'B3', 'B4', 'B8']).divide(10000)
    return x.select(['B2', 'B3', 'B4']).reduce(ee.Reducer.mean()).rename('bright').addBands(x.normalizedDifference(['B8', 'B4']).rename('ndvi'))
def s1(y):
    return (ee.ImageCollection('COPERNICUS/S1_GRD').filterDate(f'{y}-01-01', f'{y}-04-01').filter(ee.Filter.eq('instrumentMode', 'IW'))
            .filter(ee.Filter.listContains('transmitterReceiverPolarisation', 'VH')).select('VH').mean())
def dwm(y, b): return DW.filterDate(f'{y}-01-01', f'{y}-04-01').select(b).mean()
M = {(y, m): s2(f'{y}-{m:02d}-01', f'{y}-{m:02d}-01' if False else ee.Date(f'{y}-{m:02d}-01').advance(1, 'month')) for y in (2025, 2026) for m in (1, 2, 3)}
A25, A26 = s2('2025-01-01', '2025-04-01'), s2('2026-01-01', '2026-04-01')
d_b = A26.select('bright').subtract(A25.select('bright')); d_n = A26.select('ndvi').subtract(A25.select('ndvi')); d_vh = s1(2026).subtract(s1(2025))
def stats(img, g):
    return img.reduceRegion(ee.Reducer.percentile([16, 50, 84, 95]), g, 10, crs='EPSG:32643', maxPixels=1e9, tileScale=4)
feats, counts = [], []
for code, (name, ab) in VIL.items():
    g = V.filter(ee.Filter.Or(ee.Filter.eq('VILLAGE_CODE', code), ee.Filter.eq('VILLAGE_CODE', str(code)))).first().geometry()
    sb = stats(d_b.rename('x'), g).getInfo(); sv = stats(d_vh.rename('x'), g).getInfo()
    zb = d_b.subtract(sb['x_p50']).divide(max((sb['x_p84'] - sb['x_p16']) / 2, 1e-4))
    zv = d_vh.subtract(sv['x_p50']).divide(max((sv['x_p84'] - sv['x_p16']) / 2, 1e-4))
    hold = ee.Image(0)
    for m in (1, 2, 3):
        dm = M[(2026, m)].select('bright').subtract(M[(2025, m)].select('bright'))
        p95 = stats(dm.rename('x'), g).getInfo()['x_p95']
        hold = hold.add(dm.gt(p95).unmask(0))
    cand = (zb.gte(2.5).And(hold.gte(2)).And(d_n.lte(-0.05).Or(zv.gte(1.5)))
            .And(dwm(2025, 'water').lt(0.5)).And(A25.select('bright').lt(0.14)).And(oldmask)).unmask(0).clip(g)
    size = cand.selfMask().connectedPixelCount(64, True).unmask(0); cand = cand.And(size.gte(2))
    pid = cand.selfMask().connectedComponents(ee.Kernel.square(1), 64).select('labels')
    polys = pid.addBands(cand.selfMask()).reduceToVectors(geometry=g, scale=10, crs='EPSG:32643', geometryType='polygon', eightConnected=True,
                                                          labelProperty='pid', reducer=ee.Reducer.count(), maxPixels=1e9, tileScale=4)
    props = ee.Image.cat([d_b.rename('d_bright'), zb.rename('z_bright'), d_n.rename('d_ndvi'), d_vh.rename('d_vh'), A25.select('bright').rename('bright_25'),
                          A26.select('bright').rename('bright_26'), dwm(2025, 'built').rename('base_2025'), dwm(2026, 'built').rename('now_2026'),
                          DW.filterDate('2026-02-01', '2026-03-01').select('built').mean().subtract(DW.filterDate('2025-02-01', '2025-03-01').select('built').mean()).rename('feb_rise')])
    pf = props.reduceRegions(polys, ee.Reducer.mean(), 10, crs='EPSG:32643', tileScale=4).getInfo()['features']
    pf = sorted(pf, key=lambda f: -(f['properties'].get('z_bright') or 0))
    for i, f in enumerate(pf, 1):
        p = f['properties']
        feats.append({'type': 'Feature', 'geometry': f['geometry'], 'properties': dict(
            id=f'INF-{ab}-{i:03d}', village=name, area_m2=p['count'] * 100, **{k: round(p.get(k) or 0, 3) for k in
            ('z_bright', 'd_bright', 'd_ndvi', 'd_vh', 'bright_25', 'bright_26', 'base_2025', 'now_2026', 'feb_rise')})})
    counts.append(dict(village=name, candidates=len(pf), px=sum(f['properties']['count'] for f in pf)))
    print(counts[-1], flush=True)
json.dump({'type': 'FeatureCollection', 'features': feats}, open(f'{O}/candidates.geojson', 'w'))
w = csv.DictWriter(open(f'{O}/counts.csv', 'w'), fieldnames=list(counts[0])); w.writeheader(); w.writerows(counts)
print('total', len(feats))
