"""Step 0: push district boundaries (14) and one district's villages to GEE assets."""
import sys, csv, json, ee
from dr_common import *
init()
csv.field_size_limit(10**9)
# districts
feats = []
r = csv.reader(open(f'{ROOT}/DISTRICT_BOUNDARY.csv', encoding='utf-8-sig')); next(r); next(r)
for row in r:
    if row[3] == 'Kerala':
        polys = parse_multipolygon(row[1])
        feats.append(ee.Feature(ee.Geometry.MultiPolygon(polys), {'DISTRICT': row[2]}))
print('districts', len(feats))
t = ee.batch.Export.table.toAsset(ee.FeatureCollection(feats), 'kerala_districts', f'{ASSETS}/kerala_districts'); t.start(); print(t.id)
# villages of all Kerala, in district chunks (lets every district run reuse them)
g = json.load(open(f'{ROOT}/kerala_villages.geojson'))
fv = []
for f in g['features']:
    p = f['properties']; gm = f['geometry']
    polys = gm['coordinates'] if gm['type'] == 'MultiPolygon' else [gm['coordinates']]
    polys = [[[[round(x, 5), round(y, 5)] for x, y in ring] for ring in poly] for poly in polys]
    fv.append(ee.Feature(ee.Geometry.MultiPolygon(polys), {
        'VILLAGE_CODE': int(p['VILLAGE_CODE']), 'VILLAGE_NAME': p['VILLAGE_NAME'] or '',
        'DISTRICT': p['DISTRICT_NAME'], 'TALUK': p['SUB_DISTRICT_NAME'], 'AREA_KM2': p.get('AREA_KM2') or 0,
        'NAMED': 1 if p['VILLAGE_NAME'] else 0}))
dname = sys.argv[1] if len(sys.argv) > 1 else 'Ernakulam'
sub = [f for f, src in zip(fv, g['features']) if src['properties']['DISTRICT_NAME'] == dname]
t = ee.batch.Export.table.toAsset(ee.FeatureCollection(sub), f'villages_{dname}', f'{ASSETS}/villages_{dname.lower()}'); t.start(); print(dname, len(sub), t.id)
