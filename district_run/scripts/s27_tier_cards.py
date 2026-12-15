"""Tier A/B/C site cards (245 sites): coordinates (lon, lat + DMS), Esri Wayback timeline (every distinct capture at the
site since 2023, found by probing each Wayback release's tilemap), and a Sentinel-2 monthly strip Dec 2024 - Nov 2026
with the detected change month outlined. Then one PDF per tier."""
import csv, json, io, os, re, math, datetime, requests, ee, img2pdf
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw, ImageFont
from dr_common import *
init()
dl = 'ernakulam'; OUT = f'{ROOT}/district_run/{dl}'; CD = f'{OUT}/tier_cards'; PD = f'{OUT}/PDF_Reports/6_TierABC_Cards'
os.makedirs(PD, exist_ok=True)
S = requests.Session(); S.headers['User-Agent'] = 'geo-research-client/1.0'
S.mount('https://', requests.adapters.HTTPAdapter(pool_connections=32, pool_maxsize=128))
CFG = S.get('https://s3-us-west-2.amazonaws.com/config.maptiles.arcgis.com/waybackconfig.json', timeout=60).json()
REL = sorted([(re.search(r'\d{4}-\d{2}-\d{2}', v['itemTitle']).group(), int(k), v) for k, v in CFG.items() if re.search(r'\d{4}-\d{2}-\d{2}', v['itemTitle'])])
RID = {r[1]: r for r in REL}
PROBE = [r for r in REL if r[0] >= '2023-01-01']
TM = 'https://wayback.maptiles.arcgis.com/arcgis/rest/services/World_Imagery/MapServer/tilemap'
HN = '/System/Library/Fonts/HelveticaNeue.ttc'
F1 = ImageFont.truetype(HN, 22, index=1); F2 = ImageFont.truetype(HN, 16); F3 = ImageFont.truetype(HN, 13); FB = ImageFont.truetype(HN, 18, index=1); F4 = ImageFont.truetype(HN, 15, index=1)
TC = {'A': (214, 39, 40), 'B': (242, 142, 43), 'C': (78, 121, 167)}
MONTHS = [(2024, 12)] + [(2025, m) for m in range(1, 13)] + [(2026, m) for m in range(1, 12)]
MN = ['', 'Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
CSP = ee.ImageCollection('GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED')
SITES = [r for r in csv.DictReader(open(f'{OUT}/sites_all.csv')) if r['tier'] in ('A', 'B', 'C')]
GEO = {f['properties']['site_id']: f['geometry'] for f in json.load(open(f'{OUT}/sites_all.geojson'))['features'] if f['properties']['tier'] in ('A', 'B', 'C')}
VIS = json.load(open(f'{OUT}/visual_check_claude.json'))

def dms(v, p, n):
    h = p if v >= 0 else n; v = abs(v); d = int(v); m = int((v - d) * 60); s = (v - d - m / 60) * 3600; return f"{d}°{m:02d}'{s:04.1f}\"{h}"
def txy(lon, lat, z):
    n = 2 ** z; return ((lon + 180) / 360 * n * 256, (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n * 256)
def capture(rel, lon, lat):
    base = rel[2]['metadataLayerUrl'].rstrip('/')
    for lyr in (4, 5, 6, 3):
        try:
            q = S.get(f'{base}/{lyr}/query', params=dict(geometry=f'{lon},{lat}', geometryType='esriGeometryPoint', inSR=4326, spatialRel='esriSpatialRelIntersects', outFields='SRC_DATE2', returnGeometry='false', f='json'), timeout=30).json()
            if q.get('features'): return datetime.datetime.fromtimestamp(q['features'][0]['attributes']['SRC_DATE2'] / 1000, datetime.UTC).strftime('%Y-%m-%d')
        except Exception: pass
def timeline(lon, lat):
    """Distinct Wayback imagery at the site: probe every release since 2023, keep the release that actually serves the tile."""
    fx, fy = txy(lon, lat, 17); x, y = int(fx // 256), int(fy // 256)
    def probe(r):
        try:
            t = S.get(f'{TM}/{r[1]}/17/{y}/{x}', timeout=20).json()
            return (t.get('select') or [r[1]])[0] if t.get('data', [0])[0] else None
        except Exception: return None
    ids = {i for i in map(probe, PROBE) if i in RID}
    caps = {}
    for i in ids:
        d = capture(RID[i], lon, lat)
        if d and d >= '2022-06-01' and d not in caps: caps[d] = RID[i]
    return sorted(caps.items())
def chip(rel, lon, lat, geom, z, size=228):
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
        pts = [(txy(p, q, z)[0] - x0, txy(p, q, z)[1] - y0) for p, q in poly[0]]; d.line(pts + [pts[0]], fill=(255, 230, 0), width=2)
    return im
def s2_strip(lon, lat, geom):
    pt = ee.Geometry.Point([lon, lat]); reg = pt.buffer(160).bounds()
    ol = ee.Image().byte().paint(ee.FeatureCollection([ee.Feature(ee.Geometry(geom))]), 1, 1).visualize(palette=['ffff00'])
    fr = []
    for y, m in MONTHS:
        s = ee.Date.fromYMD(y, m, 1)
        c = (ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED').filterBounds(pt).filterDate(s, s.advance(1, 'month')).linkCollection(CSP, ['cs_cdf'])
             .map(lambda i: i.updateMask(i.select('cs_cdf').gte(0.6))))
        fr.append(ee.ImageCollection([ee.Image.constant([25, 25, 25]).visualize(min=0, max=255), c.median().visualize(bands=['B4', 'B3', 'B2'], min=150, max=2200, gamma=1.25), ol]).mosaic())
    url = ee.ImageCollection(fr).getFilmstripThumbURL({'dimensions': 96, 'region': reg, 'format': 'png', 'crs': 'EPSG:3857'})
    st = Image.open(io.BytesIO(requests.get(url, timeout=300).content)).convert('RGB'); w, h = st.size; n = len(MONTHS)
    if h >= w: fh = h // n; return [st.crop((0, k * fh, w, (k + 1) * fh)) for k in range(n)]
    fw = w // n; return [st.crop((k * fw, 0, (k + 1) * fw, h)) for k in range(n)]

order = {'A': 0, 'B': 1, 'C': 2}
SITES.sort(key=lambda r: (order[r['tier']], -float(r['score'] or 0)))
cnt = {'A': 0, 'B': 0, 'C': 0}
for r in SITES: cnt[r['tier']] += 1; r['code'] = f"{r['tier']}-{cnt[r['tier']]:03d}"
def card(r):
    os.makedirs(f"{CD}/{r['tier']}", exist_ok=True); fn = f"{CD}/{r['tier']}/{r['code']}.jpg"
    if os.path.exists(fn): return 'skip'
    lon, lat = float(r['lon']), float(r['lat']); geom = GEO[r['site_id']]; z = 18 if float(r['area_m2']) < 2500 else 17
    frames = None
    for k in range(3):
        try: frames = s2_strip(lon, lat, geom); break
        except Exception: pass
    tl = timeline(lon, lat)[-6:]
    W, H = 1440, 700; C = Image.new('RGB', (W, H), 'white'); d = ImageDraw.Draw(C); col = TC[r['tier']]
    d.rectangle((0, 0, 10, H), fill=col)
    jm = r['jump_month'] if r['jump_month'] not in ('', 'None') else ''
    jl = f"{MN[int(jm[4:6])]} {jm[:4]}" if jm else 'undated'
    d.text((24, 12), f"{r['code']}  ·  Tier {r['tier']}  ·  {r['village']} ({r['taluk']})  ·  {int(float(r['area_m2']))} m²", font=F1, fill=(11, 11, 11))
    v = VIS.get(r['site_id'])
    d.text((24, 42), f"Change month (radar step): {jl}   |   signals: {r['agreeing']}   |   radar step {r['radar_step_db'] or 'n/a'} dB   |   persistence: radar {r['radar_check'] or 'n/a'}, NDVI {r['ndvi_check'] or 'n/a'}, DW {r['dw_check'] or 'n/a'}" + (f"   |   first look: {v['label']}" if v else ''), font=F2, fill=(82, 81, 78))
    d.text((24, 66), f"Esri Wayback / Google Earth search (longitude, latitude):  {lon:.6f}, {lat:.6f}      ·      {dms(lat, 'N', 'S')} {dms(lon, 'E', 'W')}", font=FB, fill=(13, 54, 107))
    y0 = 100; d.text((24, y0), f"Esri Wayback - every distinct high-res capture at this site since mid-2022 ({len(tl)} shown, newest right)", font=F4, fill=(11, 11, 11))
    for k, (dt, rel) in enumerate(tl):
        x = 24 + k * 236; im = chip(rel, lon, lat, geom, z); C.paste(im, (x, y0 + 24))
        after = jm and dt[:7].replace('-', '') >= jm
        d.text((x + 2, y0 + 24 + 230), f"captured {dt}", font=F3, fill=(214, 39, 40) if after else (11, 11, 11))
    if not tl: d.text((24, y0 + 60), 'No Wayback capture found', font=F2, fill=(214, 39, 40))
    d.text((24 + 6 * 236 - 330, y0), 'red date = captured after the change month', font=F3, fill=(214, 39, 40))
    y1 = y0 + 24 + 252
    d.text((24, y1), 'Sentinel-2 monthly (10 m, clear-pixel median), Dec 2024 - Nov 2026 - red frame = detected change month; Feb = compared seasons', font=F4, fill=(11, 11, 11))
    fw = 108
    for k, (yy, m) in enumerate(MONTHS):
        row, cidx = k // 12, k % 12; x = 24 + cidx * (fw + 6); yy0 = y1 + 24 + row * (fw + 26)
        if frames: C.paste(frames[k].resize((fw, fw)), (x, yy0))
        else: d.rectangle((x, yy0, x + fw, yy0 + fw), fill=(220, 220, 220))
        tag = f'{yy}{m:02d}'
        if tag == jm: d.rectangle((x - 3, yy0 - 3, x + fw + 2, yy0 + fw + 2), outline=(214, 39, 40), width=4)
        elif m == 2: d.rectangle((x - 2, yy0 - 2, x + fw + 1, yy0 + fw + 1), outline=(37, 106, 191), width=2)
        d.text((x + 2, yy0 + fw + 3), f"{MN[m]} {str(yy)[2:]}", font=F3, fill=(214, 39, 40) if tag == jm else (82, 81, 78))
    C.save(fn, quality=82); return 'ok'
with ThreadPoolExecutor(16) as ex: res = list(ex.map(card, SITES))
print('cards', res.count('ok'), res.count('skip'))
csv.DictWriter(open(f'{CD}/tier_cards_index.csv', 'w'), fieldnames=['code', 'tier', 'village', 'taluk', 'lon', 'lat', 'jump_month', 'site_id']).writeheader()
with open(f'{CD}/tier_cards_index.csv', 'a') as fh:
    w = csv.writer(fh)
    for r in SITES: w.writerow([r['code'], r['tier'], r['village'], r['taluk'], r['lon'], r['lat'], r['jump_month'], r['site_id']])
# PDFs
HP = 2122; WP = 1500; FT = ImageFont.truetype(HN, 54, index=1); FS = ImageFont.truetype(HN, 28); FF = ImageFont.truetype(HN, 22)
NAME = {'A': 'Tier A - lasting radar step + at least 4 signals', 'B': 'Tier B - 3 signals + lasting change', 'C': 'Tier C - 2 signals (leads)'}
def jb(im):
    b = io.BytesIO(); im.save(b, 'JPEG', quality=82); return b.getvalue()
for t in 'ABC':
    files = sorted(f for f in os.listdir(f'{CD}/{t}') if f.endswith('.jpg'))
    cov = Image.new('RGB', (WP, HP), 'white'); d = ImageDraw.Draw(cov)
    d.text((90, 160), f'Ernakulam · {NAME[t]}', font=FT, fill=(13, 54, 107))
    d.text((90, 250), f'{len(files)} sites · change window Feb 2025 -> Feb 2026 · one card per site', font=FS, fill=(82, 81, 78))
    y = 340
    for line in ['How to read a card:', '· line 3: coordinates as LONGITUDE, LATITUDE - paste into the Esri Wayback search box as-is (or use the N/E form)',
                 '· middle row: every distinct Esri Wayback capture at the site since mid-2022, oldest left, newest right;',
                 '  a red capture date means that image was taken after the detected change month',
                 '· bottom rows: one Sentinel-2 image per month, Dec 2024 to Nov 2026;',
                 '  red frame = change month (radar step), blue frames = the two Februaries that were compared',
                 '· Tier A/B are candidates until the human check; the site code matches the map plates PDF']:
        d.text((90, y), line, font=FF, fill=(60, 60, 60)); y += 36
    pages = [jb(cov)]
    for i in range(0, len(files), 3):
        pg = Image.new('RGB', (WP, HP), 'white'); dd = ImageDraw.Draw(pg)
        for k, f in enumerate(files[i:i + 3]): pg.paste(Image.open(f'{CD}/{t}/{f}'), (30, 20 + k * 700))
        dd.text((30, HP - 40), f'Ernakulam · Tier {t} · page {i // 3 + 2}', font=FF, fill=(138, 137, 132)); pages.append(jb(pg))
    open(f'{PD}/Tier_{t}_site_cards.pdf', 'wb').write(img2pdf.convert(pages, layout_fun=img2pdf.get_layout_fun((img2pdf.mm_to_pt(210), img2pdf.mm_to_pt(297)))))
    print('pdf', t, len(files))
