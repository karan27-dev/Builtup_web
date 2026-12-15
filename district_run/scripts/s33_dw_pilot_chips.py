"""Validation cards for the DW-only pilot: stratified sample of new-built patches (>= 4 px) per village.
Card: Esri Wayback before (latest capture <= 2025-03-31) and latest capture, Sentinel-2 Feb 2025 and Feb 2026 (cs_cdf >= 0.6 median).
Output: dw_pilot/cards/<id>.jpg, dw_pilot/sample.csv, contact sheets dw_pilot/sheets/sheet_XX.jpg (6 cards each) for labelling."""
import json, glob, os, io, csv, random, requests, ee
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw, ImageFont
from dr_common import *
import wb
init()
D = f'{ROOT}/district_run/ernakulam/dw_pilot'; CD = f'{D}/cards'; SD = f'{D}/sheets'; os.makedirs(CD, exist_ok=True); os.makedirs(SD, exist_ok=True)
VIL = {627965: 'Karukutty', 627964: 'Parakkadavu', 627981: 'Kunnukara', 627951: 'Kizhakkambalam', 627966: 'Mookkannoor', 627995: 'Edavanakkad'}
HN = '/System/Library/Fonts/HelveticaNeue.ttc'; F1 = ImageFont.truetype(HN, 17, index=1); F2 = ImageFont.truetype(HN, 14)
CSP = ee.ImageCollection('GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED')
random.seed(7); S = []
for code, name in VIL.items():
    P = [p for p in json.load(open(f'{D}/raw_{code}.json')) if p['properties']['count'] >= 4]
    for grp in ([p for p in P if p['properties']['feb_ok'] >= 0.5], [p for p in P if p['properties']['feb_ok'] < 0.5]):
        for p in random.sample(grp, min(6, len(grp))): S.append((code, name, p))
def centroid(g):
    pts = [c for poly in g['coordinates'] for c in poly[0]] if g['type'] == 'MultiPolygon' else g['coordinates'][0]
    return sum(x for x, _ in pts) / len(pts), sum(y for _, y in pts) / len(pts)
def s2(lon, lat, geom):
    pt = ee.Geometry.Point([lon, lat]); reg = pt.buffer(120).bounds()
    ol = ee.Image().byte().paint(ee.FeatureCollection([ee.Feature(ee.Geometry(geom))]), 1, 1).visualize(palette=['ffff00'])
    fr = []
    for y in (2025, 2026):
        c = (ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED').filterBounds(pt).filterDate(f'{y}-02-01', f'{y}-03-01').linkCollection(CSP, ['cs_cdf'])
             .map(lambda i: i.updateMask(i.select('cs_cdf').gte(0.6))))
        fr.append(ee.ImageCollection([c.median().visualize(bands=['B4', 'B3', 'B2'], min=150, max=2200, gamma=1.25), ol]).mosaic())
    im = Image.open(io.BytesIO(requests.get(ee.ImageCollection(fr).getFilmstripThumbURL({'dimensions': 228, 'region': reg, 'format': 'png', 'crs': 'EPSG:3857'}), timeout=200).content)).convert('RGB')
    w, h = im.size
    return [im.crop((0, k * h // 2, w, (k + 1) * h // 2)) for k in range(2)] if h > w else [im.crop((k * w // 2, 0, (k + 1) * w // 2, h)) for k in range(2)]
def card(i, t):
    code, name, p = t; pr = p['properties']; g = p['geometry']; lon, lat = centroid(g); pid = f'P{i:03d}'
    tl = wb.timeline(lon, lat)
    bef = [x for x in tl if x[0] <= '2025-03-31']; aft = tl[-1] if tl else None
    bef = bef[-1] if bef else (tl[0] if tl else None)
    row = dict(pid=pid, village=name, lon=round(lon, 6), lat=round(lat, 6), px=pr['count'], b25=round(pr['b25'], 3), b26=round(pr['b26'], 3),
               c25=round(pr['c25'], 3), c26=round(pr['c26'], 3), t25=round(pr['t25'], 3), t26=round(pr['t26'], 3), dfeb=round(pr['dfeb'], 3) if pr.get('dfeb') is not None else '',
               feb_ok=int(pr['feb_ok'] >= 0.5), strong=int(pr['strong'] >= 0.5), wb_before=bef[0] if bef else '', wb_after=aft[0] if aft else '')
    C = Image.new('RGB', (4 * 236 + 16, 300), 'white'); d = ImageDraw.Draw(C)
    d.text((8, 6), f"{pid} {name}  {pr['count']} px  built {row['b25']:.2f}->{row['b26']:.2f}  trees {row['t25']:.2f}->{row['t26']:.2f}  Feb d {row['dfeb']}  feb_ok {row['feb_ok']}", font=F1, fill=(11, 11, 11))
    ims, labs = [], []
    if bef: ims.append(wb.chip(bef[1], lon, lat, g, 18)); labs.append(f'Wayback {bef[0]}')
    if aft and aft != bef: ims.append(wb.chip(aft[1], lon, lat, g, 18)); labs.append(f'Wayback {aft[0]}')
    try:
        a, b = s2(lon, lat, g); ims += [a.resize((228, 228)), b.resize((228, 228))]; labs += ['S2 Feb 2025', 'S2 Feb 2026']
    except Exception as e: print(pid, 's2 fail', str(e)[:60])
    for k, (im, lb) in enumerate(zip(ims, labs)):
        C.paste(im, (8 + k * 236, 32)); d.text((10 + k * 236, 264), lb, font=F2, fill=(60, 60, 60))
    C.save(f'{CD}/{pid}.jpg', quality=85); return row
with ThreadPoolExecutor(12) as ex: rows = list(ex.map(lambda a: card(*a), enumerate(S, 1)))
w = csv.DictWriter(open(f'{D}/sample.csv', 'w'), fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
fs = sorted(glob.glob(f'{CD}/P*.jpg'))
for s in range(0, len(fs), 6):
    sh = Image.new('RGB', (960, 6 * 300), 'white')
    for k, f in enumerate(fs[s:s + 6]): sh.paste(Image.open(f), (0, k * 300))
    sh.save(f'{SD}/sheet_{s // 6 + 1:02d}.jpg', quality=85)
print('cards', len(rows), 'sheets', (len(fs) + 5) // 6)
