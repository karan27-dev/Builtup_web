"""Save cloud-only outputs to the PC: dated Sentinel-2 composites and the change rasters as GeoTIFF tiles, plus KML/GeoJSON."""
import sys, os, json, csv, requests, ee
from concurrent.futures import ThreadPoolExecutor
from dr_common import *
from dr_lib import season_filter, season_months, s2_col
init()
DIST = sys.argv[1] if len(sys.argv) > 1 else 'Ernakulam'
dl = DIST.lower(); OUT = f'{ROOT}/district_run/{dl}'; R = f'{OUT}/rasters'
V = ee.FeatureCollection(f'{ASSETS}/villages_{dl}'); M = season_months()
W, S, E, N = json.load(open(f'{OUT}/overview_meta.json'))['bbox']
step = 0.1
tiles = [(round(W + i * step, 3), round(S + j * step, 3)) for i in range(int((E - W) / step) + 1) for j in range(int((N - S) / step) + 1)]
B = ee.Image(f'{ASSETS}/{dl}_base')
prods = {
    's2_feb2025_rgb': s2_col(V.geometry().bounds(), season_filter(2025, M)).median().visualize(bands=['B4', 'B3', 'B2'], min=150, max=2200, gamma=1.25),
    's2_feb2026_rgb': s2_col(V.geometry().bounds(), season_filter(2026, M)).median().visualize(bands=['B4', 'B3', 'B2'], min=150, max=2200, gamma=1.25),
    'change_d_vv_p_ndvi_int16x100': B.select(['d_vv', 'd_p', 'd_ndvi', 'd_ratio', 'd_bsi', 'd_ndbi']).multiply(100).round().toInt16(),
    'masks_uint8': B.select(['water', 'coconut', 'steep', 'quarry', 'built_exist', 'unstable', 'radar_ok', 'tclass']).toUint8(),
}
def get(args):
    name, (x, y) = args
    fn = f'{R}/{name}/{name}_{x:.2f}_{y:.2f}.tif'
    if os.path.exists(fn): return 'skip'
    reg = ee.Geometry.Rectangle([x, y, x + step, y + step], 'EPSG:4326', False)
    for t in range(3):
        try:
            url = prods[name].getDownloadURL({'region': reg, 'scale': 10, 'crs': 'EPSG:32643', 'format': 'GEO_TIFF'})
            r = requests.get(url, timeout=300)
            if r.status_code == 200 and len(r.content) > 1000:
                open(fn, 'wb').write(r.content); return 'ok'
        except Exception as e:
            err = str(e)[:80]
    return 'fail'
for n in prods: os.makedirs(f'{R}/{n}', exist_ok=True)
jobs = [(n, t) for n in prods for t in tiles]
with ThreadPoolExecutor(6) as ex: res = list(ex.map(get, jobs))
import collections; print(collections.Counter(res), len(tiles), 'tiles per product')

# vector copies: KML of A/B/C sites, village ranking GeoJSON with polygons
g = json.load(open(f'{OUT}/sites_all.geojson'))
keep = [f for f in g['features'] if f['properties']['tier'] in ('A', 'B', 'C')]
json.dump({'type': 'FeatureCollection', 'features': keep}, open(f'{OUT}/gis/{dl}_sites_tierABC.geojson', 'w'))
col = {'A': 'ff3d26d7', 'B': 'ff248af0', 'C': 'ffc2904a'}
def esc(s): return str(s).replace('&', '&amp;').replace('<', '&lt;')
k = ['<?xml version="1.0" encoding="UTF-8"?><kml xmlns="http://www.opengis.net/kml/2.2"><Document><name>' + DIST + ' new construction sites</name>']
for t in 'ABC': k.append(f'<Style id="t{t}"><LineStyle><color>{col[t]}</color><width>3</width></LineStyle><PolyStyle><color>66{col[t][2:]}</color></PolyStyle></Style>')
for f in keep:
    p = f['properties']; gm = f['geometry']
    polys = gm['coordinates'] if gm['type'] == 'MultiPolygon' else [gm['coordinates']]
    desc = ''.join(f'<b>{esc(a)}</b>: {esc(b)}<br/>' for a, b in p.items())
    geo = ''.join('<Polygon><outerBoundaryIs><LinearRing><coordinates>' + ' '.join(f'{x},{y}' for x, y in poly[0]) + '</coordinates></LinearRing></outerBoundaryIs></Polygon>' for poly in polys)
    k.append(f'<Placemark><name>Tier {p["tier"]} · {esc(p["village"])}</name><styleUrl>#t{p["tier"]}</styleUrl><description><![CDATA[{desc}]]></description><MultiGeometry>{geo}</MultiGeometry></Placemark>')
k.append('</Document></kml>')
open(f'{OUT}/gis/{dl}_sites_tierABC.kml', 'w').write(''.join(k))
vr = {int(r['village_code']): r for r in csv.DictReader(open(f'{OUT}/village_ranking.csv'))}
vf = [dict(type='Feature', geometry=f['geometry'], properties=vr[int(f['properties']['VILLAGE_CODE'])])
      for f in json.load(open(f'{ROOT}/kerala_villages.geojson'))['features'] if int(f['properties']['VILLAGE_CODE']) in vr]
json.dump({'type': 'FeatureCollection', 'features': vf}, open(f'{OUT}/gis/{dl}_village_ranking.geojson', 'w'))
print('vectors saved')
