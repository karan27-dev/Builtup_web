"""AlphaEarth Foundations (Google Satellite Embedding V1, 64-d per 10 m pixel per year) features for labelled patches.
Per patch: mean 2024 and 2025 embedding (64 + 64), cosine similarity 2024 vs 2025 (pixel-wise dot, then mean and min).
Usage: python s58_alphaearth_features.py <patches.geojson> <out.csv>"""
import ee, json, csv, sys
from dr_common import *
init()
src, out = sys.argv[1], sys.argv[2]
E = ee.ImageCollection('GOOGLE/SATELLITE_EMBEDDING/V1/ANNUAL')
e24 = E.filterDate('2024-01-01', '2025-01-01').mosaic(); e25 = E.filterDate('2025-01-01', '2026-01-01').mosaic()
B = e25.bandNames()
dot = e24.multiply(e25).reduce(ee.Reducer.sum()).rename('cos_24_25')
img = ee.Image.cat([e25.rename(B.map(lambda b: ee.String(b).cat('_25'))), e24.rename(B.map(lambda b: ee.String(b).cat('_24'))), dot])
red = ee.Reducer.mean().combine(ee.Reducer.min().unweighted().forEachBand(dot) if False else ee.Reducer.mean(), '', False)
G = json.load(open(src))['features']
fc = ee.FeatureCollection([ee.Feature(ee.Geometry(f['geometry']), {'id': f['properties']['id']}) for f in G])
res = []
for i in range(0, len(G), 100):
    res += img.reduceRegions(ee.FeatureCollection(fc.toList(100, i)), ee.Reducer.mean(), 10, crs='EPSG:32643', tileScale=4).getInfo()['features']
    mins = dot.reduceRegions(ee.FeatureCollection(fc.toList(100, i)), ee.Reducer.min(), 10, crs='EPSG:32643').getInfo()['features']
    mm = {f['properties']['id']: f['properties'].get('min') for f in mins}
    for f in res[-len(mins):]: f['properties']['cos_24_25_min'] = mm[f['properties']['id']]
    print(i, flush=True)
rows = [{k: (round(v, 5) if isinstance(v, float) else v) for k, v in f['properties'].items()} for f in res]
keys = ['id'] + sorted({k for r in rows for k in r} - {'id'})
w = csv.DictWriter(open(out, 'w'), fieldnames=keys); w.writeheader(); w.writerows(rows); print('rows', len(rows))
