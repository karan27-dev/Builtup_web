"""Human-check cards for all 416 DW-pilot patches.
Row 1: Esri Wayback 2025 (capture closest to 15 Feb 2025 within Dec 2024-Apr 2025, else latest before May 2025)
       Esri Wayback 2026 (capture closest to 15 Feb 2026 within Dec 2025-Apr 2026, else latest available, flagged)
       + all distinct Wayback capture dates at the site
Row 2: Sentinel-2 monthly median (Cloud Score+ cs_cdf >= 0.6) Jan, Feb, Mar 2025 | Jan, Feb, Mar 2026, with clear-scene counts
Footer: tick boxes NEW / CLEARED / NO CHANGE / UNSURE.
Outputs: dw_pilot/human_check/cards/<id>.jpg, human_check/human_check_sheet.csv, PDF_Reports/7_DW_Pilot/HumanCheck_<village>.pdf"""
import json, os, io, csv, datetime, requests, ee, img2pdf
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw, ImageFont
from dr_common import *
import wb
init()
D = f'{ROOT}/district_run/ernakulam/dw_pilot'; O = os.environ.get('CARD_OUT', f'{D}/human_check'); CD = f'{O}/cards'; os.makedirs(CD, exist_ok=True)
PD = f'{ROOT}/district_run/ernakulam/PDF_Reports/7_DW_Pilot'
HN = '/System/Library/Fonts/HelveticaNeue.ttc'
F1 = ImageFont.truetype(HN, 20, index=1); F2 = ImageFont.truetype(HN, 15); F3 = ImageFont.truetype(HN, 14); FB = ImageFont.truetype(HN, 15, index=1)
CSP = ee.ImageCollection('GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED')
GJ = json.load(open(os.environ.get('CARD_PATCHES', f'{D}/final/patches_all.geojson')))['features']
if os.environ.get('TEST'): GJ = GJ[:2]
MON = [(2025, 1), (2025, 2), (2025, 3), (2026, 1), (2026, 2), (2026, 3)]
MN = ['', 'Jan', 'Feb', 'Mar']
def cen(g):
    pts = [c for poly in g['coordinates'] for c in poly[0]] if g['type'] == 'MultiPolygon' else g['coordinates'][0]
    return sum(x for x, _ in pts) / len(pts), sum(y for _, y in pts) / len(pts)
def days(a, b): return abs((datetime.date.fromisoformat(a) - datetime.date.fromisoformat(b)).days)
def pick(tl, target, lo, hi):
    win = [t for t in tl if lo <= t[0] <= hi]
    if win: return min(win, key=lambda t: days(t[0], target)), ''
    return None, ''
def s2(lon, lat, geom):
    pt = ee.Geometry.Point([lon, lat]); reg = pt.buffer(110).bounds()
    ol = ee.Image().byte().paint(ee.FeatureCollection([ee.Feature(ee.Geometry(geom))]), 1, 1).visualize(palette=['ffff00'])
    fr, nn = [], []
    for y, m in MON:
        s = ee.Date.fromYMD(y, m, 1)
        c = (ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED').filterBounds(pt).filterDate(s, s.advance(1, 'month')).linkCollection(CSP, ['cs_cdf']))
        clear = c.map(lambda i: i.set('cl', i.select('cs_cdf').reduceRegion(ee.Reducer.mean(), pt.buffer(30), 10).get('cs_cdf'))).filter(ee.Filter.gte('cl', 0.6))
        nn.append(clear.size())
        cm = c.map(lambda i: i.updateMask(i.select('cs_cdf').gte(0.6)))
        fr.append(ee.ImageCollection([ee.Image.constant([25, 25, 25]).visualize(min=0, max=255), cm.median().visualize(bands=['B4', 'B3', 'B2'], min=150, max=2200, gamma=1.25), ol]).mosaic())
    url = ee.ImageCollection(fr).getFilmstripThumbURL({'dimensions': 160, 'region': reg, 'format': 'png', 'crs': 'EPSG:3857'})
    im = Image.open(io.BytesIO(requests.get(url, timeout=200).content)).convert('RGB'); w, h = im.size; n = len(MON)
    frames = [im.crop((0, k * h // n, w, (k + 1) * h // n)) for k in range(n)] if h > w else [im.crop((k * w // n, 0, (k + 1) * w // n, h)) for k in range(n)]
    return frames, ee.List(nn).getInfo()
def card(f):
    pr = f['properties']; g = f['geometry']; pid = pr['id']; lon, lat = cen(g); fn = f'{CD}/{pid}.jpg'
    tl = wb.timeline(lon, lat)
    b, _ = pick(tl, '2025-02-15', '2024-12-01', '2025-04-30'); bnote = ''
    if not b:
        old = [t for t in tl if t[0] < '2025-05-01']; b = old[-1] if old else None; bnote = ' (no Jan-Mar 2025 capture)'
    a, _ = pick(tl, '2026-02-15', '2025-12-01', '2026-04-30'); anote = ''
    if not a:
        a = tl[-1] if tl and (not b or tl[-1][0] > b[0]) else None; anote = ' (no Jan-Mar 2026 capture)' if a else ' (no capture after 2025)'
    row = dict(id=pid, village=pr['village'], lon=round(lon, 6), lat=round(lat, 6), area_m2=pr['area_m2'],
               wayback_2025=b[0] if b else '', wayback_2026=a[0] if a else '', all_wayback_dates=' '.join(t[0] for t in tl),
               dw_base_2025=pr['base_2025'], dw_now_2026=pr['now_2026'], dw_feb_rise=pr['feb_rise'],
               google_maps=f'https://www.google.com/maps/@{lat:.6f},{lon:.6f},19z', human_label='', human_notes='', checked_by='')
    W, H = 1010, 640; C = Image.new('RGB', (W, H), 'white'); d = ImageDraw.Draw(C)
    d.text((12, 8), f"{pid}  ·  {pr['village']}   ·   lon, lat  {lon:.6f}, {lat:.6f}   ·   {int(pr['area_m2']):,} m²", font=F1, fill=(11, 11, 11))
    d.text((12, 36), f"DW built median Jan-Mar: 2025 {pr['base_2025']:.2f}  to  2026 {pr['now_2026']:.2f}   |   Feb-Feb rise {pr['feb_rise']:+.2f}   |   Wayback captures here: {', '.join(t[0] for t in tl[-6:]) or 'none'}", font=F3, fill=(82, 81, 78))
    for k, (rel, lab) in enumerate(((b, f"Wayback 2025: {b[0] if b else 'n/a'}{bnote}"), (a, f"Wayback 2026: {a[0] if a else 'n/a'}{anote}"))):
        im = wb.chip(rel[1], lon, lat, g, 18, size=330) if rel else Image.new('RGB', (330, 330), (225, 225, 225))
        C.paste(im, (12 + k * 342, 62)); d.text((14 + k * 342, 396), lab, font=FB if not (bnote if k == 0 else anote) else F3, fill=(11, 11, 11) if not (bnote if k == 0 else anote) else (214, 39, 40))
    # human check box (right of the Wayback pair)
    x0 = 12 + 2 * 342 + 8
    d.rectangle((x0, 62, W - 12, 392), outline=(200, 199, 194), width=2)
    d.text((x0 + 14, 74), 'HUMAN CHECK', font=FB, fill=(13, 54, 107))
    for i, t in enumerate(['NEW building / roof', 'CLEARED site / construction', 'NO CHANGE', 'Trees cut / crop only', 'UNSURE']):
        yy = 112 + i * 44; d.rectangle((x0 + 14, yy, x0 + 36, yy + 22), outline=(60, 60, 60), width=2); d.text((x0 + 46, yy + 2), t, font=F2, fill=(40, 40, 40))
    d.text((x0 + 14, 340), 'Notes: ______________________', font=F3, fill=(110, 110, 110)); d.text((x0 + 14, 364), 'Checked by: _________________', font=F3, fill=(110, 110, 110))
    try:
        frames, nn = s2(lon, lat, g)
        d.text((12, 424), 'Sentinel-2 monthly median, clear pixels only (Cloud Score+ ≥ 0.6) - yellow = patch; n = clear scenes in the month', font=FB, fill=(11, 11, 11))
        for k, ((y, m), fr) in enumerate(zip(MON, frames)):
            x = 12 + k * 165 + (14 if k >= 3 else 0)
            C.paste(fr.resize((155, 155)), (x, 450)); d.text((x + 2, 610), f'{MN[m]} {y}  (n={nn[k]})', font=F3, fill=(11, 11, 11) if nn[k] else (214, 39, 40))
        d.line((12 + 3 * 165 + 5, 450, 12 + 3 * 165 + 5, 605), fill=(214, 39, 40), width=3)
    except Exception as e:
        d.text((12, 470), f'Sentinel-2 failed: {str(e)[:80]}', font=F3, fill=(214, 39, 40))
    C.save(fn, quality=86)
    return row
with ThreadPoolExecutor(16) as ex: rows = list(ex.map(card, GJ))
w = csv.DictWriter(open(f'{O}/human_check_sheet.csv', 'w'), fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
# PDFs: 3 cards per A4 page
PW, PH = 1500, 2122; FT = ImageFont.truetype(HN, 46, index=1); FS = ImageFont.truetype(HN, 26)
def pb(im): b = io.BytesIO(); im.save(b, 'JPEG', quality=84); return b.getvalue()
for name in sorted({r['village'] for r in rows}):
    R = [r for r in rows if r['village'] == name]; pages = []
    cov = Image.new('RGB', (PW, PH), 'white'); d = ImageDraw.Draw(cov)
    d.text((90, 150), f'{name}: human check of {len(R)} candidate patches', font=FT, fill=(13, 54, 107))
    for i, s in enumerate(['Each card: Esri Wayback closest to February 2025 and to February 2026 (Jan-Mar window; red text = outside it),',
                           'and Sentinel-2 monthly images for Jan, Feb, Mar 2025 and Jan, Feb, Mar 2026. Yellow outline = detected patch.',
                           'Tick one box per card. Enter the result in human_check_sheet.csv (column human_label: NEW / CLR / NC / VEG / UNSURE).',
                           'Coordinates are LONGITUDE, LATITUDE: paste as-is into the Esri Wayback search box.',
                           'If the Wayback 2026 image is older than the change, judge on the Sentinel-2 strip (bare soil, bright roof).',
                           f'Wayback 2026 within Jan-Mar 2026 for {sum(1 for r in R if r["wayback_2026"][:7] in ("2026-01", "2026-02", "2026-03"))} of {len(R)} patches.']):
        d.text((90, 240 + i * 44), s, font=FS, fill=(60, 60, 60))
    pages.append(pb(cov))
    for s in range(0, len(R), 3):
        pg = Image.new('RGB', (PW, PH), 'white')
        for k, r in enumerate(R[s:s + 3]):
            c = Image.open(f"{CD}/{r['id']}.jpg"); c = c.resize((int(c.width * 1.42), int(c.height * 1.42))); pg.paste(c, ((PW - c.width) // 2, 30 + k * 690))
        ImageDraw.Draw(pg).text((40, PH - 48), f'{name} · human check · page {s // 3 + 2}', font=FS, fill=(138, 137, 132)); pages.append(pb(pg))
    open(f"{PD}/{os.environ.get('CARD_PDF_PREFIX', 'HumanCheck_')}{name}.pdf", 'wb').write(img2pdf.convert(pages, layout_fun=img2pdf.get_layout_fun((img2pdf.mm_to_pt(210), img2pdf.mm_to_pt(297)))))
    print(name, len(R), flush=True)
import collections
print('wayback 2026 month', collections.Counter(r['wayback_2026'][:7] for r in rows))
print('wayback 2025 month', collections.Counter(r['wayback_2025'][:7] for r in rows))
