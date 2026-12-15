"""Random sample of recent targets per category: dated Sentinel-2 single-scene chips (before Nov 2025 / latest Nov 2026)
for visual checking. Uses the exact scene dates and times stored in targets_all.csv."""
import csv, json, random, io, sys, requests, ee
from PIL import Image, ImageDraw, ImageFont
from concurrent.futures import ThreadPoolExecutor
from dr_common import *
init()
OUT = f'{ROOT}/district_run/ernakulam'; RC = f'{OUT}/recent_check_v2'
import os; os.makedirs(RC, exist_ok=True)
T = [t for t in csv.DictReader(open(f'{OUT}/targets_all.csv')) if t['source'] == 'recent']
geo = {f['id']: f['geometry'] for f in json.load(open(f'{OUT}/cache_ernakulam_recent_sites_v2.json'))}
random.seed(11); S = []
for c, n in (('NEW_BUILDING', 12), ('POSSIBLE_ROOF', 12), ('SITE_PREP', 12)):
    pool = [t for t in T if t['category'] == c]; S += random.sample(pool, min(n, len(pool)))
F = ImageFont.truetype('/System/Library/Fonts/HelveticaNeue.ttc', 18)
def chip(t, when):
    pt = ee.Geometry.Point([float(t['lon']), float(t['lat'])]); reg = pt.buffer(250).bounds(); d0 = when[:10]
    img = ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED').filterBounds(pt).filterDate(d0, ee.Date(d0).advance(1, 'day')).first()
    ol = ee.Image().byte().paint(ee.FeatureCollection([ee.Feature(ee.Geometry(geo[t['site_id']]))]), 1, 2).visualize(palette=['ffff00'])
    v = ee.ImageCollection([ee.Image(img).visualize(bands=['B4', 'B3', 'B2'], min=150, max=2200, gamma=1.25), ol]).mosaic()
    im = Image.open(io.BytesIO(requests.get(v.getThumbURL({'dimensions': 360, 'region': reg, 'format': 'png'}), timeout=200).content)).convert('RGB')
    ImageDraw.Draw(im).text((6, 334), when, font=F, fill=(255, 255, 255), stroke_width=2, stroke_fill=(0, 0, 0)); return im
def do(it):
    i, t = it; return i, chip(t, t['before_clear_scene']), chip(t, t['latest_clear_scene'])
with ThreadPoolExecutor(6) as ex: res = sorted(ex.map(do, enumerate(S)), key=lambda x: x[0])
for s in range(0, len(S), 12):
    sh = Image.new('RGB', (3 * (2 * 360 + 50), 4 * (360 + 34)), 'white'); d = ImageDraw.Draw(sh)
    for j, (i, b, a) in enumerate(res[s:s + 12]):
        c, r = j % 3, j // 3; x = c * (2 * 360 + 50); y = r * (360 + 34); t = S[i]
        d.text((x + 2, y + 6), f"K{i:02d} {t['category']} {t['village'][:14]} {t['area_m2']}m2 dVV {t['d_vv']}", font=F, fill=(0, 0, 0))
        sh.paste(b, (x, y + 30)); sh.paste(a, (x + 366, y + 30))
    sh.save(f'{RC}/sheet_{s // 12 + 1}.jpg', quality=85)
json.dump([dict(i=i, **S[i]) for i in range(len(S))], open(f'{RC}/sample.json', 'w'), indent=1)
print('ok', len(S))
