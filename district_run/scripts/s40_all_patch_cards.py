"""Before/after card for EVERY run-3 confirmed patch (>= 4 px) in the 6 pilot villages, plus one PDF per village.
Card: header (id, village, lon/lat, area, DW values), Esri Wayback before (latest capture <= Mar 2025) and latest capture,
Sentinel-2 Feb 2025 and Feb 2026 (cs_cdf >= 0.6 median). Ids: <village code>-<nnn>, largest patch first.
Output: dw_pilot/final/cards/<id>.jpg, final/patches_all.csv, final/patches_all.geojson, PDF_Reports/7_DW_Pilot/<village>_cards.pdf"""
import json, os, io, csv, requests, ee, img2pdf
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw, ImageFont
from dr_common import *
import wb
init()
D = f'{ROOT}/district_run/ernakulam/dw_pilot'; O = f'{D}/final'; CD = f'{O}/cards'; os.makedirs(CD, exist_ok=True)
PD = f'{ROOT}/district_run/ernakulam/PDF_Reports/7_DW_Pilot'; os.makedirs(PD, exist_ok=True)
VIL = {627965: ('Karukutty', 'KRK'), 627964: ('Parakkadavu', 'PKD'), 627981: ('Kunnukara', 'KNK'), 627951: ('Kizhakkambalam', 'KZB'),
       627966: ('Mookkannoor', 'MKN'), 627995: ('Edavanakkad', 'EDV')}
HN = '/System/Library/Fonts/HelveticaNeue.ttc'
F1 = ImageFont.truetype(HN, 18, index=1); F2 = ImageFont.truetype(HN, 14); F3 = ImageFont.truetype(HN, 13)
CSP = ee.ImageCollection('GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED')
def cen(g):
    pts = [c for poly in g['coordinates'] for c in poly[0]] if g['type'] == 'MultiPolygon' else g['coordinates'][0]
    return sum(x for x, _ in pts) / len(pts), sum(y for _, y in pts) / len(pts)
P = []
for code, (name, ab) in VIL.items():
    ps = sorted([p for p in json.load(open(f'{D}/run3/patches_{code}.json')) if p['properties']['count'] >= 4], key=lambda p: -p['properties']['count'])
    for i, p in enumerate(ps, 1): P.append((f'{ab}-{i:03d}', name, p))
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
def card(t):
    pid, name, p = t; pr = p['properties']; g = p['geometry']; lon, lat = cen(g)
    fn = f'{CD}/{pid}.jpg'
    tl = wb.timeline(lon, lat)
    bef = [x for x in tl if x[0] <= '2025-03-31']; bef = bef[-1] if bef else (tl[0] if tl else None); aft = tl[-1] if tl else None
    row = dict(id=pid, village=name, lon=round(lon, 6), lat=round(lat, 6), area_m2=pr['count'] * 100, base_2025=round(pr['base'], 3), now_2026=round(pr['now'], 3),
               rise=round(pr['d'], 3), feb_rise=round(pr['dFeb'], 3), jan_rise=round(pr['dJan'], 3), mar_rise=round(pr['dMar'], 3), nov_rise=round(pr['dNov'], 3) if pr.get('dNov') is not None else '',
               trees_2025=round(pr['t25'], 3), trees_2026=round(pr['t26'], 3), wayback_before=bef[0] if bef else '', wayback_after=aft[0] if aft else '',
               wayback_shows_after=int(bool(aft and aft != bef and aft[0] >= '2025-06-01')))
    if not os.path.exists(fn):
        C = Image.new('RGB', (4 * 236 + 16, 318), 'white'); d = ImageDraw.Draw(C)
        d.text((8, 5), f"{pid}  {name}   lon, lat {lon:.6f}, {lat:.6f}   {row['area_m2']:,} m²", font=F1, fill=(11, 11, 11))
        d.text((8, 28), f"DW built (median Jan-Mar) {row["base_2025"]:.2f} to {row["now_2026"]:.2f}  (rise {row['rise']:+.2f}, Feb {row['feb_rise']:+.2f})   trees {row["trees_2025"]:.2f} to {row["trees_2026"]:.2f}", font=F2, fill=(82, 81, 78))
        ims, labs = [], []
        if bef: ims.append(wb.chip(bef[1], lon, lat, g, 18)); labs.append(f'Wayback {bef[0]} (before)')
        if aft and aft != bef: ims.append(wb.chip(aft[1], lon, lat, g, 18)); labs.append(f'Wayback {aft[0]} (latest)')
        else: ims.append(Image.new('RGB', (228, 228), (225, 225, 225))); labs.append('no newer Wayback capture')
        try:
            a, b = s2(lon, lat, g); ims += [a.resize((228, 228)), b.resize((228, 228))]; labs += ['Sentinel-2 Feb 2025', 'Sentinel-2 Feb 2026']
        except Exception as e: print(pid, 's2 fail', str(e)[:60], flush=True)
        for k, (im, lb) in enumerate(zip(ims, labs)):
            C.paste(im, (8 + k * 236, 50)); d.text((10 + k * 236, 283), lb, font=F3, fill=(60, 60, 60))
        C.save(fn, quality=85)
    return row, g
with ThreadPoolExecutor(16) as ex: out = list(ex.map(card, P))
rows = [r for r, _ in out]
w = csv.DictWriter(open(f'{O}/patches_all.csv', 'w'), fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
json.dump({'type': 'FeatureCollection', 'features': [{'type': 'Feature', 'geometry': g, 'properties': r} for r, g in out]}, open(f'{O}/patches_all.geojson', 'w'))
# PDFs: A4 portrait pages, 6 cards per page
W, H = 1500, 2122; FT = ImageFont.truetype(HN, 46, index=1); FS = ImageFont.truetype(HN, 26)
def pb(im): b = io.BytesIO(); im.save(b, 'JPEG', quality=82); return b.getvalue()
for code, (name, ab) in VIL.items():
    R = [r for r in rows if r['village'] == name]
    if not R: continue
    pages = []; cov = Image.new('RGB', (W, H), 'white'); d = ImageDraw.Draw(cov)
    d.text((90, 150), f'{name}: new built-up candidates, 2025 to 2026', font=FT, fill=(13, 54, 107))
    for i, s in enumerate([f'{len(R)} patches, {sum(r["area_m2"] for r in R) / 1e4:.1f} ha in total, Dynamic World only (run-3 rule)',
                           'Rule: DW built median Jan-Mar 2025 < 0.30; Jan-Mar 2026 median rises >= 0.15; Feb-Feb rise >= 0.15;',
                           'rise holds in >= 2 of Jan/Feb/Mar 2026; trees fall; patch >= 4 pixels (400 m²).',
                           'Each card: Esri Wayback before and latest (capture dates), Sentinel-2 February 2025 and 2026, yellow = patch.',
                           'Coordinates are LONGITUDE, LATITUDE - paste as-is into the Esri Wayback search box.',
                           'Validation (random sample): ~13% new building, ~39% construction-related (incl. cleared sites); see evaluation report.']):
        d.text((90, 240 + i * 44), s, font=FS, fill=(60, 60, 60))
    pages.append(pb(cov))
    fs = [f"{CD}/{r['id']}.jpg" for r in R]
    for s in range(0, len(fs), 6):
        pg = Image.new('RGB', (W, H), 'white')
        for k, f in enumerate(fs[s:s + 6]):
            c = Image.open(f); c = c.resize((int(c.width * 1.45), int(c.height * 1.45))); pg.paste(c, ((W - c.width) // 2, 40 + k * 340))
        ImageDraw.Draw(pg).text((40, H - 50), f'{name} · page {s // 6 + 2}', font=FS, fill=(138, 137, 132)); pages.append(pb(pg))
    open(f'{PD}/{name}_all_patches.pdf', 'wb').write(img2pdf.convert(pages, layout_fun=img2pdf.get_layout_fun((img2pdf.mm_to_pt(210), img2pdf.mm_to_pt(297)))))
    print(name, len(R), flush=True)
print('cards', len(rows))
