"""Step 12 input: monthly site-mean series (S1 VV every month; DW built + S2 NDVI in clear months), Apr 2024 → Nov 2026."""
import sys, ee
from dr_common import *
from dr_lib import monthly, month_list
init()
DIST = sys.argv[1] if len(sys.argv) > 1 else 'Ernakulam'
dl = DIST.lower()
V = ee.FeatureCollection(f'{ASSETS}/villages_{dl}')
region = V.geometry().bounds()
sites = ee.FeatureCollection(f'{ASSETS}/{dl}_sites_v2').map(lambda f: f.set('sid', f.get('system:index')))
ML = month_list(2024, 4, 2026, 11)
bands = []
for ym in ML:
    tag = f'{ym[0]}{ym[1]:02d}'
    bands += [monthly(region, ym, 'vv').rename(f'vv_{tag}'), monthly(region, ym, 'p').rename(f'p_{tag}'),
              monthly(region, ym, 'ndvi').rename(f'n_{tag}')]
stack = ee.Image.cat(bands)
res = stack.reduceRegions(collection=sites, reducer=ee.Reducer.mean(), scale=10, crs='EPSG:32643', tileScale=8)
res = res.map(lambda f: ee.Feature(f.geometry().centroid(1), f.toDictionary()).set('sid', f.get('sid')))
t = ee.batch.Export.table.toAsset(res, f'{dl}_series_v2', f'{ASSETS}/{dl}_series_v2'); t.start(); print('series export', t.id)
