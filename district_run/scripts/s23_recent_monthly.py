"""Monthly NDVI / BSI (clear pixels, Cloud Score+ >= 0.7) and VV for every recent target site, Sep 2025 - Nov 2026.
Used to date each change to a month and to tell 'already cleared before Nov 2025' from new clearing."""
import ee
from dr_common import *
from dr_lib import s2_indices, s1_col
init()
dl = 'ernakulam'
V = ee.FeatureCollection(f'{ASSETS}/villages_{dl}'); region = V.geometry().bounds()
sites = ee.FeatureCollection(f'{ASSETS}/{dl}_recent_sites_v2').map(lambda f: f.set('sid', f.get('system:index')))
CSP = ee.ImageCollection('GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED')
bands = []
months = [(2025, m) for m in (9, 10, 11, 12)] + [(2026, m) for m in range(1, 12)]
for y, m in months:
    s = ee.Date.fromYMD(y, m, 1); f = ee.Filter.date(s, s.advance(1, 'month')); tag = f'{y}{m:02d}'
    c = (ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED').filterBounds(region).filter(f).linkCollection(CSP, ['cs_cdf'])
         .map(lambda i: i.updateMask(i.select('cs_cdf').gte(0.7))))
    o = ee.Image(ee.Algorithms.If(c.size().gt(0), s2_indices(c.median()).select(['ndvi', 'bsi']),
                                  ee.Image.constant([0, 0]).rename(['ndvi', 'bsi']).updateMask(0)))
    r = s1_col(region, f).select('VV')
    vv = ee.Image(ee.Algorithms.If(r.size().gt(0), r.mean(), ee.Image.constant(0).updateMask(0)))
    bands += [o.select('ndvi').rename(f'n_{tag}').float(), o.select('bsi').rename(f'b_{tag}').float(), vv.rename(f'v_{tag}').float()]
res = ee.Image.cat(bands).reduceRegions(collection=sites, reducer=ee.Reducer.mean(), scale=10, crs='EPSG:32643', tileScale=8)
res = res.map(lambda f: ee.Feature(f.geometry().centroid(1), f.toDictionary()).set('sid', f.get('sid')))
t = ee.batch.Export.table.toAsset(res, f'{dl}_recent_monthly', f'{ASSETS}/{dl}_recent_monthly'); t.start(); print('started', t.id)
