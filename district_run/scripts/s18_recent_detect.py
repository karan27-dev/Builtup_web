"""Recent-change detection for customer targeting: Oct-Nov 2025 vs Oct-Nov 2026 (same season, one year apart).
Pixel rule = the calibrated 'lasting disturbance' (greenness down AND bare index up), on unmasked land, sites >= 4 px.
Per-site radar change then separates NEW_BUILDING / POSSIBLE_ROOF / SITE_PREP (classified locally)."""
import ee
from dr_common import *
from dr_lib import s2_col, s2_indices, s1_col, dw_col, radar_valid
init()
dl = 'ernakulam'
V = ee.FeatureCollection(f'{ASSETS}/villages_{dl}'); geom = V.geometry(); region = geom.bounds()
B = ee.Image(f'{ASSETS}/{dl}_base')
fa = ee.Filter.date('2025-10-01', '2025-12-01'); fb = ee.Filter.date('2026-10-01', '2026-12-01')
CSP = ee.ImageCollection('GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED')
def opt(f):
    c = (ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED').filterBounds(region).filter(f).linkCollection(CSP, ['cs_cdf'])
         .map(lambda i: i.updateMask(i.select('cs_cdf').gte(0.8))))      # stricter cloud/haze mask
    return s2_indices(c.median()), c.size()
oa, na = opt(fa); ob, nb = opt(fb)
# haze check: the disturbance must also appear month by month (Oct vs Oct, Nov vs Nov)
def dmonth(m):
    a, _ = opt(ee.Filter.date(f'2025-{m:02d}-01', f'2025-{m + 1:02d}-01')); b, _ = opt(ee.Filter.date(f'2026-{m:02d}-01', f'2026-{m + 1:02d}-01'))
    return b.select('ndvi').subtract(a.select('ndvi')).lte(-0.10).And(b.select('bsi').subtract(a.select('bsi')).gte(0.06))
both = dmonth(10).unmask(0).And(dmonth(11).unmask(0))
va = s1_col(region, fa).select('VV').median(); vb = s1_col(region, fb).select('VV').median()
pa = dw_col(region, fa).select('built').mean()
ctx = dw_col(region, ee.Filter.date('2020-12-01', '2024-04-01')).select('label')
crop = ctx.map(lambda i: i.eq(4).Or(i.eq(3))).mean()
mask = (B.select('water').Or(B.select('coconut')).Or(B.select('steep')).Or(B.select('quarry')).Or(B.select('built_exist'))).Not() \
       .And(crop.lt(0.35)).And(pa.lt(0.4))
dN = ob.select('ndvi').subtract(oa.select('ndvi')); dB = ob.select('bsi').subtract(oa.select('bsi')); dU = ob.select('ndbi').subtract(oa.select('ndbi'))
dV = vb.subtract(va).updateMask(radar_valid())
dist = dN.lte(-0.12).And(dB.gte(0.08)).And(ob.select('ndvi').lte(0.52)).And(ob.select('bsi').gte(-0.08)).And(both).And(mask).selfMask().clip(geom)
dist = dist.updateMask(dist.connectedPixelCount(100, True).gte(4))
sites = dist.reduceToVectors(geometry=geom, scale=10, crs='EPSG:32643', geometryType='polygon', eightConnected=True, labelProperty='k', maxPixels=1e11)
stats = ee.Image.cat(dN.rename('d_ndvi'), dB.rename('d_bsi'), dU.rename('d_ndbi'), dV.rename('d_vv'), ob.select('ndvi').rename('ndvi_now'),
                     ob.select('bsi').rename('bsi_now'), crop.rename('crop_flood'), pa.rename('p_before')).float()
sites = stats.reduceRegions(collection=sites, reducer=ee.Reducer.mean(), scale=10, crs='EPSG:32643', tileScale=8) \
             .map(lambda f: f.set('area_m2', f.geometry().area(1)))
print('scenes Oct-Nov 2025:', na.getInfo(), ' Oct-Nov 2026:', nb.getInfo())
t = ee.batch.Export.table.toAsset(sites, f'{dl}_recent_sites_v2', f'{ASSETS}/{dl}_recent_sites_v2'); t.start(); print('started', t.id)
