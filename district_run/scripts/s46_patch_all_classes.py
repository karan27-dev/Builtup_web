"""All DW class probabilities for the 416 labelled pilot patches: median Jan-Mar 2025, median Jan-Mar 2026, Feb 2025, Feb 2026,
plus patch max of built 2026 and Nov 2025/2026 built. Output: dw_pilot/threshold_tuning/patch_features.csv"""
import ee, csv, json, os
from dr_common import *
init()
D = f'{ROOT}/district_run/ernakulam/dw_pilot'; O = f'{D}/threshold_tuning'; os.makedirs(O, exist_ok=True)
CL = ['water', 'trees', 'grass', 'flooded_vegetation', 'crops', 'shrub_and_scrub', 'built', 'bare']
DW = ee.ImageCollection('GOOGLE/DYNAMICWORLD/V1')
def mm(y, m): s = ee.Date.fromYMD(y, m, 1); return DW.filterDate(s, s.advance(1, 'month')).select(CL).mean()
b25 = ee.ImageCollection([mm(2025, m) for m in (1, 2, 3)]).median(); b26 = ee.ImageCollection([mm(2026, m) for m in (1, 2, 3)]).median()
img = ee.Image.cat([b25.rename([f'{c}_25' for c in CL]), b26.rename([f'{c}_26' for c in CL]),
                    mm(2025, 2).select(['built', 'crops', 'trees']).rename(['built_f25', 'crops_f25', 'trees_f25']),
                    mm(2026, 2).select(['built', 'crops', 'trees']).rename(['built_f26', 'crops_f26', 'trees_f26']),
                    mm(2025, 11).select('built').rename('built_n25'), mm(2026, 11).select('built').rename('built_n26')])
G = json.load(open(f'{D}/final/patches_all.geojson'))['features']
LAB = {r['id']: r for r in csv.DictReader(open(f'{D}/human_check/final_labels_all_416.csv'))}
fc = ee.FeatureCollection([ee.Feature(ee.Geometry(f['geometry']), {'id': f['properties']['id']}) for f in G])
red = ee.Reducer.mean().combine(ee.Reducer.max().unweighted(), '', True)
res = []
for i in range(0, len(G), 100):
    sub = ee.FeatureCollection(fc.toList(100, i))
    res += img.reduceRegions(sub, red, 10, crs='EPSG:32643', tileScale=4).getInfo()['features']
    print(i, flush=True)
rows = []
for f in res:
    p = f['properties']; l = LAB[p['id']]
    r = dict(id=p['id'], village=l['village'], area_m2=l['area_m2'], tier=l['tier'], label=l['final_label'], source=l['label_source'])
    for k, v in p.items():
        if k != 'id': r[k] = round(v, 4) if isinstance(v, (int, float)) else v
    rows.append(r)
keys = sorted({k for r in rows for k in r}, key=lambda k: (k not in ('id', 'village', 'area_m2', 'tier', 'label', 'source'), k))
w = csv.DictWriter(open(f'{O}/patch_features.csv', 'w'), fieldnames=keys); w.writeheader(); w.writerows(rows)
print('rows', len(rows))
