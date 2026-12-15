"""Imagery for the district: overview maps (dated season composites) and dated before/after chips for every Tier A/B site
(Sentinel-2 single best scenes + Esri Wayback high-res with capture dates). Modification M1: a Wayback 'after' image
captured before the site's change month cannot confirm it → flagged."""
import sys, os, io, csv, json, math, re, datetime, requests, ee
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw, ImageFont
from dr_common import *
from dr_lib import season_filter, season_months, s2_col, CSP
init()
DIST = sys.argv[1] if len(sys.argv) > 1 else 'Ernakulam'
dl = DIST.lower(); OUT = f'{ROOT}/district_run/{dl}'; IMG = f'{OUT}/images'; os.makedirs(f'{IMG}/sites', exist_ok=True)
V = ee.FeatureCollection(f'{ASSETS}/villages_{dl}')
M = season_months()
S = requests.Session(); S.headers['User-Agent'] = 'geo-research-client/1.0'
try:
    FONT = ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial Bold.ttf', 20)
    FONT_S = ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf', 15)
except Exception:
    FONT = FONT_S = ImageFont.load_default()

def stamp(im, title, sub):
    d = ImageDraw.Draw(im, 'RGBA'); w, h = im.size
    d.rectangle((0, h - 52, w, h), fill=(8, 18, 32, 190))
    d.text((12, h - 49), title, font=FONT, fill=(255, 255, 255, 255))
    d.text((12, h - 24), sub, font=FONT_S, fill=(190, 214, 235, 255))
    return im

# ---------------- district overview ----------------
def overview():
    b = V.geometry().bounds().getInfo()['coordinates'][0]
    W, Sx = min(p[0] for p in b), min(p[1] for p in b); E, N = max(p[0] for p in b), max(p[1] for p in b)
    reg = ee.Geometry.Rectangle([W, Sx, E, N], 'EPSG:4326', False)
    dims = {'dimensions': 2400, 'region': reg, 'crs': 'EPSG:4326', 'format': 'jpg'}
    info = {}
    for y in (2025, 2026):
        col = s2_col(reg, season_filter(y, M))
        dates = col.aggregate_array('system:time_start').getInfo()
        info[y] = dict(n=len(dates), first=datetime.datetime.utcfromtimestamp(min(dates)/1000).strftime('%Y-%m-%d'),
                       last=datetime.datetime.utcfromtimestamp(max(dates)/1000).strftime('%Y-%m-%d'))
        vis = col.median().visualize(bands=['B4', 'B3', 'B2'], min=150, max=2200, gamma=1.25)
        open(f'{IMG}/overview_s2_{y}.jpg', 'wb').write(S.get(vis.getThumbURL(dims), timeout=600).content)
        dw = ee.ImageCollection('GOOGLE/DYNAMICWORLD/V1').filterBounds(reg).filter(season_filter(y, M)).select('built').mean()
        vis = dw.visualize(min=0, max=0.8, palette=['0b1220', '24304a', '6b3a6e', 'c2536b', 'f29b4b', 'ffe8a3'])
        open(f'{IMG}/overview_dw_{y}.jpg', 'wb').write(S.get(vis.getThumbURL(dims), timeout=600).content)
    from dr_lib import s1_col
    dvv = s1_col(reg, season_filter(2026, M)).select('VV').median().subtract(s1_col(reg, season_filter(2025, M)).select('VV').median())
    vis = dvv.updateMask(ee.Image(0).paint(V, 1).eq(1)).visualize(min=-6, max=6, palette=['2b6cb0', '0f1b2d', 'e53e3e'])
    open(f'{IMG}/overview_dvv.jpg', 'wb').write(S.get(vis.getThumbURL(dims), timeout=600).content)
    json.dump(dict(bbox=[W, Sx, E, N], seasons=info, months=M), open(f'{OUT}/overview_meta.json', 'w'), indent=1)
    print('overview', info)

# ---------------- Sentinel-2 single best scenes ----------------
def best_scene(pt, start, end, latest=False):
    col = (ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED').filterBounds(pt).filterDate(start, end)
           .linkCollection(CSP, ['cs_cdf']))
    col = col.map(lambda i: i.set('cs', i.select('cs_cdf').reduceRegion(ee.Reducer.min(), pt.buffer(250), 20).get('cs_cdf')))
    col = col.filter(ee.Filter.gte('cs', 0.75))
    col = col.sort('system:time_start', not latest) if latest else col.sort('cs', False)
    return ee.Image(col.first())

def s2_chip(r, geom, tag, start, end, latest):
    pt = ee.Geometry.Point([r['lon'], r['lat']]); reg = pt.buffer(300).bounds()
    img = best_scene(pt, start, end, latest)
    try:
        d = ee.Date(img.get('system:time_start')).format('YYYY-MM-dd').getInfo()
    except Exception:
        return None
    outline = ee.Image().byte().paint(ee.FeatureCollection([ee.Feature(ee.Geometry(geom))]), 1, 2).visualize(palette=['ffd166'])
    vis = ee.ImageCollection([img.visualize(bands=['B4', 'B3', 'B2'], min=150, max=2200, gamma=1.25), outline]).mosaic()
    url = vis.getThumbURL({'dimensions': 480, 'region': reg, 'format': 'png'})
    im = Image.open(io.BytesIO(S.get(url, timeout=300).content)).convert('RGB')
    stamp(im, f"Sentinel-2 · {tag}", f"{d} · 10 m · site {r['site_id'][:10]}")
    fn = f"sites/{r['site_id']}_s2_{tag}.jpg"; im.save(f'{IMG}/{fn}', quality=88)
    return dict(file=fn, date=d)

# ---------------- Esri Wayback ----------------
CFG = S.get('https://s3-us-west-2.amazonaws.com/config.maptiles.arcgis.com/waybackconfig.json', timeout=60).json()
REL = sorted([(re.search(r'\d{4}-\d{2}-\d{2}', v['itemTitle']).group(), int(k), v) for k, v in CFG.items()
              if re.search(r'\d{4}-\d{2}-\d{2}', v['itemTitle'])])
def txy(lon, lat, z):
    n = 2 ** z; return ((lon + 180) / 360 * n, (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n)
def capture(rel, lon, lat):
    base = rel[2]['metadataLayerUrl'].rstrip('/')
    for lyr in (4, 5, 6, 3):
        try:
            q = S.get(f'{base}/{lyr}/query', params=dict(geometry=f'{lon},{lat}', geometryType='esriGeometryPoint', inSR=4326,
                      spatialRel='esriSpatialRelIntersects', outFields='SRC_DATE2,SRC_RES,NICE_DESC', returnGeometry='false', f='json'),
                      timeout=30).json()
            if not q.get('features'): continue
            a = q['features'][0]['attributes']; d = a.get('SRC_DATE2')
            d = datetime.datetime.fromtimestamp(d / 1000, datetime.UTC).strftime('%Y-%m-%d') if isinstance(d, (int, float)) else d
            return dict(date=d, res=a.get('SRC_RES'), src=a.get('NICE_DESC'))
        except Exception:
            pass
    return None
def wb_chip(rel, r, geom, tag, cap, z=18, size=640):
    fx, fy = txy(r['lon'], r['lat'], z); x0, y0 = int(fx) - 2, int(fy) - 2
    im = Image.new('RGB', (256 * 5, 256 * 5)); url = rel[2]['itemURL']
    def get(ij):
        i, j = ij
        try:
            b = S.get(url.replace('{level}', str(z)).replace('{row}', str(y0 + j)).replace('{col}', str(x0 + i)), timeout=40).content
            im.paste(Image.open(io.BytesIO(b)).convert('RGB'), (256 * i, 256 * j))
        except Exception:
            pass
    with ThreadPoolExecutor(10) as ex: list(ex.map(get, [(i, j) for i in range(5) for j in range(5)]))
    cx, cy = (fx - x0) * 256, (fy - y0) * 256
    ox, oy = cx - size / 2, cy - size / 2
    im = im.crop((int(ox), int(oy), int(ox) + size, int(oy) + size))
    d = ImageDraw.Draw(im)
    polys = geom['coordinates'] if geom['type'] == 'MultiPolygon' else [geom['coordinates']]
    for poly in polys:
        pts = []
        for lon, lat in poly[0]:
            px, py = txy(lon, lat, z); pts.append(((px - x0) * 256 - ox, (py - y0) * 256 - oy))
        d.line(pts + [pts[0]], fill=(255, 209, 102), width=3)
    res = f"{cap['res']} m" if cap and cap.get('res') else 'high-res'
    stamp(im, f"Esri Wayback · {tag}", f"captured {cap['date'] if cap else 'unknown'} · {res} · release {rel[0]}")
    fn = f"sites/{r['site_id']}_wb_{tag}.jpg"; im.save(f'{IMG}/{fn}', quality=86)
    return dict(file=fn, date=cap and cap['date'], res=cap and cap.get('res'), release=rel[0])

def do_site(r, geom):
    out = {'site_id': r['site_id']}
    try:
        out['s2_before'] = s2_chip(r, geom, 'before', '2024-12-01', '2025-04-01', False)
        out['s2_after'] = s2_chip(r, geom, 'after', '2025-12-01', '2026-12-01', True)
    except Exception as e:
        out['s2_err'] = str(e)[:200]
    try:
        before_rel = [x for x in REL if x[0] < '2024-12-01'][-1]
        after_rel = REL[-1]
        cb = capture(before_rel, r['lon'], r['lat']); ca = capture(after_rel, r['lon'], r['lat'])
        out['wb_before'] = wb_chip(before_rel, r, geom, 'before', cb)
        out['wb_after'] = wb_chip(after_rel, r, geom, 'after', ca)
        jm = r['jump_month'] or ''
        jd = f'{jm[:4]}-{jm[4:6]}-01' if jm else '2025-12-01'
        ad = (ca or {}).get('date') or '0000'
        out['wb_after_covers_change'] = ad >= jd
        out['wb_note'] = ('high-res after image is newer than the detected change month' if ad >= jd else
                          f'high-res after image ({ad}) is older than the change month ({jd[:7]}) — cannot confirm on Wayback')
    except Exception as e:
        out['wb_err'] = str(e)[:200]
    return out

if __name__ == '__main__':
    if 'overview' in sys.argv: overview(); raise SystemExit
    if 'skip-overview' not in sys.argv: overview()
    rows = [r for r in csv.DictReader(open(f'{OUT}/sites_all.csv')) if r['tier'] in ('A', 'B')]
    geoms = {f['properties']['site_id']: f['geometry'] for f in json.load(open(f'{OUT}/sites_all.geojson'))['features']}
    for r in rows:
        r['lon'] = float(r['lon']); r['lat'] = float(r['lat'])
    print('A/B sites', len(rows))
    res = []
    with ThreadPoolExecutor(4) as ex:
        for i, o in enumerate(ex.map(lambda r: do_site(r, geoms[r['site_id']]), rows)):
            res.append(o)
            if i % 10 == 0: print(i, flush=True)
    json.dump(res, open(f'{OUT}/site_images.json', 'w'), indent=1)
