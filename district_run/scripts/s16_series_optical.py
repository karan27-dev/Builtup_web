"""Extra per-site series for the 3-category classification of ALL candidates:
monthly BSI and NDBI (Apr 2024 - Nov 2026, cloud-masked Sentinel-2 medians) and baseline land-cover context
(Dynamic World crops + flooded vegetation + water share, Dec 2020 - Mar 2024)."""
import ee
from dr_common import *
from dr_lib import s2_col, s2_indices, month_list, dw_col
init()
dl = 'ernakulam'
V = ee.FeatureCollection(f'{ASSETS}/villages_{dl}'); region = V.geometry().bounds()
sites = ee.FeatureCollection(f'{ASSETS}/{dl}_sites_v2').map(lambda f: f.set('sid', f.get('system:index')))
bands = []
for y, m in month_list(2024, 4, 2026, 11):
    s = ee.Date.fromYMD(y, m, 1); f = ee.Filter.date(s, s.advance(1, 'month')); tag = f'{y}{m:02d}'
    c = s2_col(region, f)
    img = ee.Image(ee.Algorithms.If(c.size().gt(0), s2_indices(c.median()).select(['bsi', 'ndbi']),
                                    ee.Image.constant([0, 0]).rename(['bsi', 'ndbi']).updateMask(0)))
    bands += [img.select('bsi').rename(f'b_{tag}').float(), img.select('ndbi').rename(f'u_{tag}').float()]
dwb = dw_col(region, ee.Filter.date('2020-12-01', '2024-04-01')).select('label')
ctx = ee.Image.cat(dwb.map(lambda i: i.eq(4).Or(i.eq(3))).mean().rename('crop_flood_share'),
                   dwb.map(lambda i: i.eq(0)).mean().rename('water_share'),
                   dwb.map(lambda i: i.eq(6)).mean().rename('built_share')).float()
stack = ee.Image.cat(bands + [ctx])
res = stack.reduceRegions(collection=sites, reducer=ee.Reducer.mean(), scale=10, crs='EPSG:32643', tileScale=8)
res = res.map(lambda f: ee.Feature(f.geometry().centroid(1), f.toDictionary()).set('sid', f.get('sid')))
t = ee.batch.Export.table.toAsset(res, f'{dl}_series_opt', f'{ASSETS}/{dl}_series_opt'); t.start(); print('started', t.id)
