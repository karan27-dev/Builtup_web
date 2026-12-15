"""Audit of rejected candidates: simple random sample of 150 rejected sites, dated Wayback before/after chips,
contact sheets for visual labelling. Before = latest Wayback release before 1 Feb 2025; after = newest release."""
import csv, json, random, math, io, re, datetime, os, requests
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw, ImageFont
ROOT = '/Users/karan/Desktop/Kerala'; OUT = f'{ROOT}/district_run/ernakulam'; AD = f'{OUT}/rejected_audit'
os.makedirs(f'{AD}/chips', exist_ok=True)
S = requests.Session(); S.headers['User-Agent'] = 'geo-research-client/1.0'
CFG = S.get('https://s3-us-west-2.amazonaws.com/config.maptiles.arcgis.com/waybackconfig.json', timeout=60).json()
REL = sorted([(re.search(r'\d{4}-\d{2}-\d{2}', v['itemTitle']).group(), int(k), v) for k, v in CFG.items() if re.search(r'\d{4}-\d{2}-\d{2}', v['itemTitle'])])
BEF = [r for r in REL if r[0] < '2025-02-01'][-1]; AFT = REL[-1]
F = ImageFont.truetype('/System/Library/Fonts/HelveticaNeue.ttc', 22); FS = ImageFont.truetype('/System/Library/Fonts/HelveticaNeue.ttc', 17)
def txy(lon, lat, z=18):
    n = 2 ** z; return ((lon + 180) / 360 * n * 256, (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n * 256)
def capture(rel, lon, lat):
    base = rel[2]['metadataLayerUrl'].rstrip('/')
    for lyr in (4, 5, 6, 3):
        try:
            q = S.get(f'{base}/{lyr}/query', params=dict(geometry=f'{lon},{lat}', geometryType='esriGeometryPoint', inSR=4326, spatialRel='esriSpatialRelIntersects', outFields='SRC_DATE2', returnGeometry='false', f='json'), timeout=30).json()
            if q.get('features'): return datetime.datetime.fromtimestamp(q['features'][0]['attributes']['SRC_DATE2'] / 1000, datetime.UTC).strftime('%Y-%m-%d')
        except Exception: pass
def chip(rel, lon, lat, geom, size=420):
    cx, cy = txy(lon, lat); x0, y0 = int(cx - size / 2), int(cy - size / 2)
    tx0, ty0, tx1, ty1 = x0 // 256, y0 // 256, (x0 + size) // 256, (y0 + size) // 256
    im = Image.new('RGB', ((tx1 - tx0 + 1) * 256, (ty1 - ty0 + 1) * 256)); url = rel[2]['itemURL']
    def g(t):
        i, j = t
        try: im.paste(Image.open(io.BytesIO(S.get(url.replace('{level}', '18').replace('{row}', str(j)).replace('{col}', str(i)), timeout=40).content)).convert('RGB'), ((i - tx0) * 256, (j - ty0) * 256))
        except Exception: pass
    with ThreadPoolExecutor(8) as ex: list(ex.map(g, [(i, j) for i in range(tx0, tx1 + 1) for j in range(ty0, ty1 + 1)]))
    im = im.crop((x0 - tx0 * 256, y0 - ty0 * 256, x0 - tx0 * 256 + size, y0 - ty0 * 256 + size)); d = ImageDraw.Draw(im)
    ps = geom['coordinates'] if geom['type'] == 'MultiPolygon' else [geom['coordinates']]
    for poly in ps:
        pts = [(txy(a, b)[0] - x0, txy(a, b)[1] - y0) for a, b in poly[0]]; d.line(pts + [pts[0]], fill=(255, 220, 0), width=3)
    return im
rej = [r for r in csv.DictReader(open(f'{OUT}/sites_all.csv')) if r['tier'] == '-']
geo = {f['properties']['site_id']: f['geometry'] for f in json.load(open(f'{OUT}/sites_all.geojson'))['features'] if f['properties']['tier'] == '-'}
random.seed(20261202); sample = random.sample(rej, 150)
def do(k_r):
    k, r = k_r; lon, lat = float(r['lon']), float(r['lat'])
    cb, ca = capture(BEF, lon, lat), capture(AFT, lon, lat)
    b = chip(BEF, lon, lat, geo[r['site_id']]); a = chip(AFT, lon, lat, geo[r['site_id']])
    b.save(f'{AD}/chips/R{k:03d}_before.jpg', quality=85); a.save(f'{AD}/chips/R{k:03d}_after.jpg', quality=85)
    return dict(k=k, site_id=r['site_id'], village=r['village'], lon=lon, lat=lat, area_m2=r['area_m2'], agreeing=r['agreeing'],
                radar_check=r['radar_check'], ndvi_check=r['ndvi_check'], dw_check=r['dw_check'], before=cb, after=ca)
with ThreadPoolExecutor(4) as ex: meta = list(ex.map(do, enumerate(sample)))
json.dump(meta, open(f'{AD}/sample_meta.json', 'w'), indent=1)
# contact sheets: 10 sites per sheet (2 columns x 5 rows), each = before | after
W = 420
for s in range(0, 150, 10):
    sh = Image.new('RGB', (2 * (2 * W + 12) + 40, 5 * (W + 44)), 'white'); d = ImageDraw.Draw(sh)
    for i, m in enumerate(meta[s:s + 10]):
        col, row = i % 2, i // 2; x = col * (2 * W + 12 + 40); y = row * (W + 44)
        d.text((x + 4, y + 6), f"R{m['k']:03d}  {m['village'][:18]}  {int(float(m['area_m2']))} m2  [{m['agreeing']}]", font=F, fill=(0, 0, 0))
        sh.paste(Image.open(f"{AD}/chips/R{m['k']:03d}_before.jpg"), (x, y + 36)); sh.paste(Image.open(f"{AD}/chips/R{m['k']:03d}_after.jpg"), (x + W + 12, y + 36))
        d.text((x + 6, y + 36 + W - 24), f"before {m['before']}", font=FS, fill=(255, 255, 255), stroke_width=2, stroke_fill=(0, 0, 0))
        d.text((x + W + 18, y + 36 + W - 24), f"after {m['after']}", font=FS, fill=(255, 255, 255), stroke_width=2, stroke_fill=(0, 0, 0))
    sh.save(f'{AD}/sheet_{s // 10 + 1:02d}.jpg', quality=82)
print('done', len(meta), 'before release', BEF[0], 'after release', AFT[0])
