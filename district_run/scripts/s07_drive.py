"""Export everything for the district to Google Drive (folder Kerala_Builtup_<District>) through Earth Engine."""
import sys, json, csv, ee
from dr_common import *
from dr_lib import season_filter, season_months, s2_col
init()
DIST = sys.argv[1] if len(sys.argv) > 1 else 'Ernakulam'
dl = DIST.lower(); OUT = f'{ROOT}/district_run/{dl}'; FOLDER = f'Kerala_Builtup_{DIST}'
V = ee.FeatureCollection(f'{ASSETS}/villages_{dl}'); region = V.geometry().bounds(); M = season_months()
tasks = []
def go(t): t.start(); tasks.append(t.config['description'] if hasattr(t, 'config') else str(t))

# 1. classified sites (all tiers + rejected), with every attribute
g = json.load(open(f'{OUT}/sites_all.geojson'))
feats = [ee.Feature(ee.Geometry(f['geometry']), {k: (v if v is not None else '') for k, v in f['properties'].items()}) for f in g['features'] if f['properties']['tier'] in ('A', 'B', 'C')]
fc = ee.FeatureCollection(feats)
for fmt in ('GeoJSON', 'KML', 'CSV', 'SHP'):
    go(ee.batch.Export.table.toDrive(fc, f'{dl}_sites_ABC_{fmt.lower()}', FOLDER, f'{dl}_sites_tierABC', fmt))
go(ee.batch.Export.table.toDrive(ee.FeatureCollection(f'{ASSETS}/{dl}_sites_v2'), f'{dl}_all_candidates_csv', FOLDER, f'{dl}_all_13900_candidates_raw', 'CSV'))
fab = fc.filter(ee.Filter.inList('tier', ['A', 'B']))
go(ee.batch.Export.table.toDrive(fab, f'{dl}_sites_tierAB_kml', FOLDER, f'{dl}_sites_tierAB', 'KML'))
# 2. village ranking (attributes joined to village polygons)
vr = {int(r['village_code']): r for r in csv.DictReader(open(f'{OUT}/village_ranking.csv'))}
vfc = V.filter(ee.Filter.eq('NAMED', 1)).map(lambda f: f)
rows = ee.FeatureCollection([ee.Feature(None, {**r, 'village_code': int(r['village_code'])}) for r in vr.values()])
joined = ee.Join.inner().apply(vfc, rows, ee.Filter.equals(leftField='VILLAGE_CODE', rightField='village_code')) \
    .map(lambda p: ee.Feature(ee.Feature(p.get('primary')).geometry(), ee.Feature(p.get('secondary')).toDictionary()))
go(ee.batch.Export.table.toDrive(joined, f'{dl}_village_ranking_geojson', FOLDER, f'{dl}_village_ranking', 'GeoJSON'))
go(ee.batch.Export.table.toDrive(rows, f'{dl}_village_ranking_csv', FOLDER, f'{dl}_village_ranking', 'CSV'))
# 3. rasters: dated season composites (10 m GeoTIFF), DW built, base layers
for y in (2025, 2026):
    rgb = s2_col(region, season_filter(y, M)).median().select(['B4', 'B3', 'B2', 'B8', 'B11']).toUint16()
    go(ee.batch.Export.image.toDrive(rgb, f'{dl}_s2_season{y}', FOLDER, f'{dl}_s2_season{y}_B4B3B2B8B11', region=region, scale=10, crs='EPSG:32643', maxPixels=1e11))
B = ee.Image(f'{ASSETS}/{dl}_base')
go(ee.batch.Export.image.toDrive(B.toFloat(), f'{dl}_base_layers', FOLDER, f'{dl}_base_layers', region=region, scale=10, crs='EPSG:32643', maxPixels=1e11))
# 4. month check table
mc = list(csv.DictReader(open(f'{ROOT}/district_run/statewide_month_check.csv')))
go(ee.batch.Export.table.toDrive(ee.FeatureCollection([ee.Feature(None, r) for r in mc]), 'kerala_month_check_csv', FOLDER, 'kerala_month_check_2021_2024', 'CSV'))
print('started', len(tasks), 'Drive exports →', FOLDER)
