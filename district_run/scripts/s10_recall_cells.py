"""Step 18 (recall part), small sample: random 500 m cells inside the district's villages/towns.
For each cell: Wayback 'before' (latest capture before Feb 2025) and 'after' (newest), with our detected sites drawn on the after image."""
import json, random, math, io, re, datetime, requests, csv
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw, ImageFont
ROOT = '/Users/karan/Desktop/Kerala'; OUT = f'{ROOT}/district_run/ernakulam'; RC = f'{OUT}/recall'
S = requests.Session(); S.headers['User-Agent'] = 'geo-research-client/1.0'
CFG = S.get('https://s3-us-west-2.amazonaws.com/config.maptiles.arcgis.com/waybackconfig.json', timeout=60).json()
REL = sorted([(re.search(r'\d{4}-\d{2}-\d{2}', v['itemTitle']).group(), int(k), v) for k, v in CFG.items() if re.search(r'\d{4}-\d{2}-\d{2}', v['itemTitle'])])
F = ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial Bold.ttf', 22)
def txy(lon, lat, z):
    n = 2 ** z; return ((lon + 180) / 360 * n, (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n)
def capture(rel, lon, lat):
    base = rel[2]['metadataLayerUrl'].rstrip('/')
    for lyr in (4, 5, 6, 3):
        try:
            q = S.get(f'{base}/{lyr}/query', params=dict(geometry=f'{lon},{lat}', geometryType='esriGeometryPoint', inSR=4326, spatialRel='esriSpatialRelIntersects', outFields='SRC_DATE2', returnGeometry='false', f='json'), timeout=30).json()
            if q.get('features'):
                d = q['features'][0]['attributes']['SRC_DATE2']
                return datetime.datetime.fromtimestamp(d / 1000, datetime.UTC).strftime('%Y-%m-%d')
        except Exception: pass
    return None
def mosaic(rel, lon, lat, z=18, half_m=250):
    fx, fy = txy(lon, lat, z); fx, fy = fx * 256, fy * 256; mpp = 156543.03 * math.cos(math.radians(lat)) / 2 ** z; hp = half_m / mpp
    x0, y0, x1, y1 = int(fx - hp), int(fy - hp), int(fx + hp), int(fy + hp)
    tx0, ty0, tx1, ty1 = x0 // 256, y0 // 256, x1 // 256, y1 // 256
    im = Image.new('RGB', ((tx1 - tx0 + 1) * 256, (ty1 - ty0 + 1) * 256)); url = rel[2]['itemURL']
    def get(t):
        i, j = t
        try: im.paste(Image.open(io.BytesIO(S.get(url.replace('{level}', str(z)).replace('{row}', str(j)).replace('{col}', str(i)), timeout=40).content)).convert('RGB'), ((i - tx0) * 256, (j - ty0) * 256))
        except Exception: pass
    with ThreadPoolExecutor(12) as ex: list(ex.map(get, [(i, j) for i in range(tx0, tx1 + 1) for j in range(ty0, ty1 + 1)]))
    return im.crop((x0 - tx0 * 256, y0 - ty0 * 256, x1 - tx0 * 256, y1 - ty0 * 256)), (x0, y0, z)
# random cells: points inside polygons, weighted toward settled land (use DW-built > 0.2 later by eye; here plain random within polygons)
vill = [f for f in json.load(open(f'{ROOT}/kerala_villages.geojson'))['features'] if f['properties']['DISTRICT_NAME'] == 'Ernakulam']
def pip(x, y, ring):
    ins = False; j = len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i]; xj, yj = ring[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi + 1e-15) + xi: ins = not ins
        j = i
    return ins
def inside(x, y):
    for f in vill:
        g = f['geometry']; ps = g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]
        if any(pip(x, y, p[0]) for p in ps): return f['properties']
random.seed(2026)
W, Sx, E, N = json.load(open(f'{OUT}/overview_meta.json'))['bbox']
before_rel = [r for r in REL if r[0] < '2025-02-01'][-1]; after_rel = REL[-1]
sites = [f for f in json.load(open(f'{OUT}/sites_all.geojson'))['features'] if f['properties']['tier'] in ('A', 'B', 'C')]
import os
cells = json.load(open(f'{RC}/cells.json')) if os.path.exists(f'{RC}/cells.json') else []
while len(cells) < 16:
    x, y = random.uniform(W, E), random.uniform(Sx, N)
    p = inside(x, y)
    if not p: continue
    ca = capture(after_rel, x, y); cb = capture(before_rel, x, y)
    if not ca or ca < '2025-11-01' or not cb: continue          # need a post-season-2026 after image
    cells.append(dict(id=len(cells), lon=x, lat=y, village=p['VILLAGE_NAME'] or 'town', before=cb, after=ca))
    print(cells[-1], flush=True)
for c in cells:
    b, _ = mosaic(before_rel, c['lon'], c['lat']); a, (x0, y0, z) = mosaic(after_rel, c['lon'], c['lat'])
    d = ImageDraw.Draw(a); n = 0
    for f in sites:
        g = f['geometry']; ps = g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]
        for poly in ps:
            pts = [(txy(lon, lat, z)[0] * 256 - x0, txy(lon, lat, z)[1] * 256 - y0) for lon, lat in poly[0]]
            if any(0 <= px < a.size[0] and 0 <= py < a.size[1] for px, py in pts):
                n += 1; col = {'A': (215, 38, 61), 'B': (240, 138, 36), 'C': (74, 144, 194)}[f['properties']['tier']]
                d.line(pts + [pts[0]], fill=col, width=4)
    c['our_sites_in_cell'] = n
    sheet = Image.new('RGB', (b.size[0] * 2 + 10, b.size[1] + 40), (15, 23, 42)); sheet.paste(b, (0, 40)); sheet.paste(a, (b.size[0] + 10, 40))
    ImageDraw.Draw(sheet).text((8, 8), f"cell {c['id']} {c['village']}  before {c['before']}   |   after {c['after']}   our sites drawn: {n}", font=F, fill=(163, 230, 53))
    sheet.save(f"{RC}/cell_{c['id']:02d}.jpg", quality=85)
json.dump(cells, open(f'{RC}/cells.json', 'w'), indent=1)
print('done', len(cells))
