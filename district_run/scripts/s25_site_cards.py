"""One image card per recent target (233 + 265 + 3095):
  top:    Esri Wayback before (latest release before Nov 2025) and latest Wayback (newest release), with capture dates
  bottom: Sentinel-2 monthly strip Nov 2025 -> Nov 2026 (clear-pixel median per month), change month outlined in red
Resumable: existing cards are skipped. Cards go to targets/site_cards/<category>/<recency group>/<target_id>.jpg"""
import csv, json, io, os, re, math, datetime, sys, requests, ee
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw, ImageFont
from dr_common import *
init()
dl = 'ernakulam'; OUT = f'{ROOT}/district_run/{dl}'; CD = f'{OUT}/targets/site_cards'
S = requests.Session(); S.headers['User-Agent'] = 'geo-research-client/1.0'
a = requests.adapters.HTTPAdapter(pool_connections=32, pool_maxsize=128); S.mount('https://', a)
CFG = S.get('https://s3-us-west-2.amazonaws.com/config.maptiles.arcgis.com/waybackconfig.json', timeout=60).json()
REL = sorted([(re.search(r'\d{4}-\d{2}-\d{2}', v['itemTitle']).group(), int(k), v) for k, v in CFG.items() if re.search(r'\d{4}-\d{2}-\d{2}', v['itemTitle'])])
BEF = [r for r in REL if r[0] < '2025-11-01'][-1]; AFT = REL[-1]
HN = '/System/Library/Fonts/HelveticaNeue.ttc'
F1 = ImageFont.truetype(HN, 22, index=1); F2 = ImageFont.truetype(HN, 17); F3 = ImageFont.truetype(HN, 14); F4 = ImageFont.truetype(HN, 15, index=1)
CAT = {'NEW_BUILDING': ('New building', (214, 39, 40)), 'POSSIBLE_ROOF': ('Possible new roof', (242, 142, 43)), 'SITE_PREP': ('Site preparation', (140, 86, 75))}
MONTHS = [(2025, 11), (2025, 12)] + [(2026, m) for m in range(1, 12)]
MN = ['', 'Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
CSP = ee.ImageCollection('GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED')
T = [t for t in csv.DictReader(open(f'{OUT}/targets_all.csv')) if t['source'] == 'recent']
GEO = {f['id']: f['geometry'] for f in json.load(open(f'{OUT}/cache_ernakulam_recent_sites_v2.json'))}

def txy(lon, lat, z=18):
    n = 2 ** z; return ((lon + 180) / 360 * n * 256, (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n * 256)
def capture(rel, lon, lat):
    base = rel[2]['metadataLayerUrl'].rstrip('/')
    for lyr in (4, 5, 6, 3):
        try:
            q = S.get(f'{base}/{lyr}/query', params=dict(geometry=f'{lon},{lat}', geometryType='esriGeometryPoint', inSR=4326, spatialRel='esriSpatialRelIntersects', outFields='SRC_DATE2,SRC_RES', returnGeometry='false', f='json'), timeout=30).json()
            if q.get('features'):
                at = q['features'][0]['attributes']
                return datetime.datetime.fromtimestamp(at['SRC_DATE2'] / 1000, datetime.UTC).strftime('%Y-%m-%d'), at.get('SRC_RES')
        except Exception: pass
    return None, None
def wb_chip(rel, lon, lat, geom, size=340, z=18):
    cx, cy = txy(lon, lat, z); x0, y0 = int(cx - size / 2), int(cy - size / 2)
    tx0, ty0, tx1, ty1 = x0 // 256, y0 // 256, (x0 + size) // 256, (y0 + size) // 256
    im = Image.new('RGB', ((tx1 - tx0 + 1) * 256, (ty1 - ty0 + 1) * 256), (30, 30, 30)); url = rel[2]['itemURL']
    for i in range(tx0, tx1 + 1):
        for j in range(ty0, ty1 + 1):
            try: im.paste(Image.open(io.BytesIO(S.get(url.replace('{level}', str(z)).replace('{row}', str(j)).replace('{col}', str(i)), timeout=40).content)).convert('RGB'), ((i - tx0) * 256, (j - ty0) * 256))
            except Exception: pass
    im = im.crop((x0 - tx0 * 256, y0 - ty0 * 256, x0 - tx0 * 256 + size, y0 - ty0 * 256 + size)); d = ImageDraw.Draw(im)
    ps = geom['coordinates'] if geom['type'] == 'MultiPolygon' else [geom['coordinates']]
    for poly in ps:
        pts = [(txy(p, q, z)[0] - x0, txy(p, q, z)[1] - y0) for p, q in poly[0]]; d.line(pts + [pts[0]], fill=(255, 230, 0), width=3)
    return im
def s2_strip(lon, lat, geom):
    pt = ee.Geometry.Point([lon, lat]); reg = pt.buffer(160).bounds()
    ol = ee.Image().byte().paint(ee.FeatureCollection([ee.Feature(ee.Geometry(geom))]), 1, 1).visualize(palette=['ffff00'])
    frames = []
    for y, m in MONTHS:
        s = ee.Date.fromYMD(y, m, 1)
        c = (ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED').filterBounds(pt).filterDate(s, s.advance(1, 'month')).linkCollection(CSP, ['cs_cdf'])
             .map(lambda i: i.updateMask(i.select('cs_cdf').gte(0.6))))
        img = c.median().visualize(bands=['B4', 'B3', 'B2'], min=150, max=2200, gamma=1.25)
        frames.append(ee.ImageCollection([ee.Image.constant([25, 25, 25]).visualize(min=0, max=255), img, ol]).mosaic())
    url = ee.ImageCollection(frames).getFilmstripThumbURL({'dimensions': 96, 'region': reg, 'format': 'png', 'crs': 'EPSG:3857'})
    strip = Image.open(io.BytesIO(requests.get(url, timeout=300).content)).convert('RGB')
    w, h = strip.size; n = len(MONTHS)
    if h >= w: fh = h // n; return [strip.crop((0, k * fh, w, (k + 1) * fh)) for k in range(n)]
    fw = w // n; return [strip.crop((k * fw, 0, (k + 1) * fw, h)) for k in range(n)]

def card(t):
    cat = t['category']; grp = t['recency_group']; d_ = f"{CD}/{cat}/{grp.split(' - ')[0]}_{grp.split(' - ')[1].split(' (')[0].replace(' ', '_')}"
    os.makedirs(d_, exist_ok=True); fn = f"{d_}/{t['target_id']}.jpg"
    if os.path.exists(fn): return 'skip'
    lon, lat = float(t['lon']), float(t['lat']); geom = GEO[t['site_id']]
    for attempt in range(3):
        try:
            frames = s2_strip(lon, lat, geom); break
        except Exception as e:
            frames = None; err = str(e)[:60]
    cb, rb = capture(BEF, lon, lat); ca, ra = capture(AFT, lon, lat)
    z = 18 if float(t['area_m2']) < 2500 else (17 if float(t['area_m2']) < 12000 else 16)
    wb_b = wb_chip(BEF, lon, lat, geom, z=z); wb_a = wb_chip(AFT, lon, lat, geom, z=z)
    W, H = 1440, 640; C = Image.new('RGB', (W, H), 'white'); d = ImageDraw.Draw(C)
    nm, col = CAT[cat]
    d.rectangle((0, 0, 10, H), fill=col)
    d.text((24, 14), f"{t['target_id']}  ·  {nm}  ·  {t['village']} ({t['taluk']})", font=F1, fill=(11, 11, 11))
    cm = t['change_month']
    d.text((24, 46), f"Change month: {t['change_month_label'] or 'undated'}   |   {grp.split(' - ')[1]}   |   {t['area_m2']} m²   |   {float(t['lat']):.5f}, {float(t['lon']):.5f}", font=F2, fill=(82, 81, 78))
    C.paste(wb_b, (24, 82)); C.paste(wb_a, (24 + 350, 82))
    d.text((28, 82 + 344), f"Wayback before · captured {cb or 'n/a'}", font=F3, fill=(11, 11, 11))
    d.text((28 + 350, 82 + 344), f"Wayback latest · captured {ca or 'n/a'}", font=F3, fill=(11, 11, 11))
    covers = bool(ca and cm and ca[:7].replace('-', '') >= cm)
    tx = 24 + 700 + 24; ty = 90
    lines = [('Why this category', F4), (t.get('status_note') or {'NEW_BUILDING': 'cleared + strong radar rise (hard structure)', 'POSSIBLE_ROOF': 'cleared + weak radar rise'}[cat], F2), ('', F2),
             ('Evidence (Nov 2025 -> Nov 2026)', F4), (f"greenness change  {t['d_ndvi']}", F2), (f"bare-soil change  +{t['d_bsi']}", F2), (f"radar VV change   {t['d_vv']} dB", F2), ('', F2),
             ('Satellite scenes used', F4), (f"before: {t['before_clear_scene']}", F2), (f"latest: {t['latest_clear_scene']}", F2), ('', F2),
             ('High-res check', F4), ('Wayback latest is AFTER the change month' if covers else 'Wayback latest is OLDER than the change -', F2),
             ('' if covers else 'use the monthly Sentinel-2 strip below', F2)]
    for s_, f_ in lines:
        d.text((tx, ty), s_, font=f_, fill=(11, 11, 11) if f_ is F4 else (60, 60, 60)); ty += 22 if s_ else 10
    y0 = 82 + 372; fw = 104
    d.text((24, y0), 'Sentinel-2 monthly (10 m, clear-pixel median) - red frame = detected change month', font=F4, fill=(11, 11, 11))
    for k, (y, m) in enumerate(MONTHS):
        x = 24 + k * (fw + 6); yy = y0 + 26
        if frames: C.paste(frames[k].resize((fw, fw)), (x, yy))
        else: d.rectangle((x, yy, x + fw, yy + fw), fill=(220, 220, 220))
        tag = f'{y}{m:02d}'
        if tag == cm: d.rectangle((x - 3, yy - 3, x + fw + 2, yy + fw + 2), outline=(214, 39, 40), width=4)
        d.text((x + 2, yy + fw + 4), f"{MN[m]} {str(y)[2:]}", font=F3, fill=(214, 39, 40) if tag == cm else (82, 81, 78))
    C.save(fn, quality=80)
    return 'ok'
order = {'NEW_BUILDING': 0, 'POSSIBLE_ROOF': 1, 'SITE_PREP': 2}
T.sort(key=lambda t: (order[t['category']], t['recency_group'], t['target_id']))
done = 0
with ThreadPoolExecutor(28) as ex:
    for r in ex.map(lambda t: (lambda: card(t))() if True else None, T):
        done += 1
        if done % 100 == 0: print(done, flush=True)
print('cards done', done)
