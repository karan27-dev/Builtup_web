"""District sheet poster (Sylithe brand): latest Esri Wayback base, built-up layer, detected sites, metrics panel, dated insets."""
import json, math, io, re, csv, datetime, collections, requests, ee
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from dr_common import *
init()
DIST = 'Ernakulam'; dl = 'ernakulam'; OUT = f'{ROOT}/district_run/{dl}'; FD = f'{ROOT}/district_run/fonts'
S = requests.Session(); S.headers['User-Agent'] = 'geo-research-client/1.0'
NAVY, LIME, GREEN, INK, MUTE, WHITE = (15, 23, 42), (163, 230, 53), (59, 122, 30), (22, 32, 46), (148, 163, 184), (255, 255, 255)
CA, CB, CC = (239, 68, 68), (249, 115, 22), (96, 165, 250)
def font(name, size, var):
    f = ImageFont.truetype(f'{FD}/{name}.ttf', size); f.set_variation_by_name(var); return f
H1 = font('SpaceGrotesk', 64, 'Bold'); H2 = font('SpaceGrotesk', 34, 'Bold'); BIG = font('SpaceGrotesk', 78, 'Bold')
MID = font('SpaceGrotesk', 44, 'Bold'); T = font('DMSans', 25, 'Regular'); TB = font('DMSans', 25, 'SemiBold'); TS = font('DMSans', 21, 'Regular')

# ---------- Wayback latest release ----------
CFG = S.get('https://s3-us-west-2.amazonaws.com/config.maptiles.arcgis.com/waybackconfig.json', timeout=60).json()
REL = sorted([(re.search(r'\d{4}-\d{2}-\d{2}', v['itemTitle']).group(), int(k), v) for k, v in CFG.items() if re.search(r'\d{4}-\d{2}-\d{2}', v['itemTitle'])])
LATEST = REL[-1]
def txy(lon, lat, z):
    n = 2 ** z; return ((lon + 180) / 360 * n * 256, (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n * 256)
def capture(rel, lon, lat):
    base = rel[2]['metadataLayerUrl'].rstrip('/')
    for lyr in (4, 5, 6, 3):
        try:
            q = S.get(f'{base}/{lyr}/query', params=dict(geometry=f'{lon},{lat}', geometryType='esriGeometryPoint', inSR=4326, spatialRel='esriSpatialRelIntersects', outFields='SRC_DATE2,SRC_RES', returnGeometry='false', f='json'), timeout=30).json()
            if q.get('features'):
                a = q['features'][0]['attributes']
                return datetime.datetime.fromtimestamp(a['SRC_DATE2'] / 1000, datetime.UTC).strftime('%Y-%m-%d'), a.get('SRC_RES')
        except Exception: pass
    return None
# district polygon (Census district layer)
csv.field_size_limit(10 ** 9)
r = csv.reader(open(f'{ROOT}/DISTRICT_BOUNDARY.csv', encoding='utf-8-sig')); next(r); next(r)
dpoly = [parse_multipolygon(row[1]) for row in r if row[2] == DIST and row[3] == 'Kerala'][0]
xs = [p[0] for poly in dpoly for p in poly[0]]; ys = [p[1] for poly in dpoly for p in poly[0]]
W, Sx, E, N = min(xs) - 0.01, min(ys) - 0.01, max(xs) + 0.01, max(ys) + 0.01
Z = 13
X0, Y0 = txy(W, N, Z); X1, Y1 = txy(E, Sx, Z)
tx0, ty0, tx1, ty1 = int(X0 // 256), int(Y0 // 256), int(X1 // 256), int(Y1 // 256)
mos = Image.new('RGB', ((tx1 - tx0 + 1) * 256, (ty1 - ty0 + 1) * 256))
def gt(t):
    i, j = t
    try: mos.paste(Image.open(io.BytesIO(S.get(LATEST[2]['itemURL'].replace('{level}', str(Z)).replace('{row}', str(j)).replace('{col}', str(i)), timeout=60).content)).convert('RGB'), ((i - tx0) * 256, (j - ty0) * 256))
    except Exception: pass
with ThreadPoolExecutor(16) as ex: list(ex.map(gt, [(i, j) for i in range(tx0, tx1 + 1) for j in range(ty0, ty1 + 1)]))
base = mos.crop((int(X0 - tx0 * 256), int(Y0 - ty0 * 256), int(X1 - tx0 * 256), int(Y1 - ty0 * 256)))
print('base', base.size)
# capture dates across the district (grid sample of the latest release)
pts = [(W + (E - W) * (i + .5) / 8, Sx + (N - Sx) * (j + .5) / 6) for i in range(8) for j in range(6)]
with ThreadPoolExecutor(8) as ex: caps = [c for c in ex.map(lambda p: capture(LATEST, *p), pts) if c]
dates = sorted(c[0] for c in caps); res = collections.Counter(c[1] for c in caps)
print('captures', dates[0], dates[len(dates) // 2], dates[-1], res)

# ---------- map composition ----------
MW, MH = 2350, 1560
sc = min(MW / base.size[0], MH / base.size[1]); bw, bh = int(base.size[0] * sc), int(base.size[1] * sc)
m = base.resize((bw, bh), Image.LANCZOS)
def P(lon, lat):
    x, y = txy(lon, lat, Z); return ((x - X0) * sc, (y - Y0) * sc)
# dim outside district
mask = Image.new('L', m.size, 0); dm = ImageDraw.Draw(mask)
for poly in dpoly: dm.polygon([P(*p) for p in poly[0]], fill=255)
dark = Image.blend(m, Image.new('RGB', m.size, NAVY), 0.72)
m = Image.composite(m, dark, mask)
# built-up layer: Dynamic World built ≥ 0.35, season 2026 (Feb), rendered in Web Mercator on the same box
from dr_lib import season_filter, season_months
reg = ee.Geometry.Rectangle([W, Sx, E, N], 'EPSG:4326', False)
dwb = ee.ImageCollection('GOOGLE/DYNAMICWORLD/V1').filterBounds(reg).filter(season_filter(2026, season_months())).select('built').mean()
url = dwb.gte(0.35).selfMask().visualize(palette=['fde68a']).getThumbURL({'region': reg, 'crs': 'EPSG:3857', 'dimensions': f'{bw}x{bh}', 'format': 'png'})
bl = Image.open(io.BytesIO(S.get(url, timeout=600).content)).convert('RGBA').resize((bw, bh))
a = bl.split()[3].point(lambda v: int(v * 0.42)); bl.putalpha(Image.composite(a, Image.new('L', m.size, 0), mask))
m = Image.alpha_composite(m.convert('RGBA'), bl)
d = ImageDraw.Draw(m, 'RGBA')
for f in json.load(open(f'{ROOT}/kerala_villages.geojson'))['features']:
    if f['properties']['DISTRICT_NAME'] != DIST: continue
    g = f['geometry']; ps = g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]
    for poly in ps: d.line([P(*p) for p in poly[0]] + [P(*poly[0][0])], fill=(255, 255, 255, 90), width=1)
for poly in dpoly: d.line([P(*p) for p in poly[0]] + [P(*poly[0][0])], fill=LIME + (255,), width=4)
sites = list(csv.DictReader(open(f'{OUT}/sites_all.csv')))
for s_ in sites:
    if s_['tier'] == 'C':
        x, y = P(float(s_['lon']), float(s_['lat'])); d.ellipse((x - 4, y - 4, x + 4, y + 4), fill=CC + (230,))
glow = Image.new('RGBA', m.size, (0, 0, 0, 0)); gd = ImageDraw.Draw(glow)
for s_ in sites:
    if s_['tier'] in ('A', 'B'):
        x, y = P(float(s_['lon']), float(s_['lat'])); r_ = 26 if s_['tier'] == 'A' else 18
        gd.ellipse((x - r_, y - r_, x + r_, y + r_), fill=(CA if s_['tier'] == 'A' else CB) + (110,))
m = Image.alpha_composite(m, glow.filter(ImageFilter.GaussianBlur(9))); d = ImageDraw.Draw(m, 'RGBA')
for t in ('B', 'A'):
    for s_ in sites:
        if s_['tier'] != t: continue
        x, y = P(float(s_['lon']), float(s_['lat'])); r_ = 11 if t == 'A' else 8
        d.ellipse((x - r_, y - r_, x + r_, y + r_), fill=(CA if t == 'A' else CB) + (255,), outline=WHITE + (255,), width=3)
# scale bar + north
mpp = 156543.03 * math.cos(math.radians((N + Sx) / 2)) / 2 ** Z / sc; L10 = 10000 / mpp
bx, by = 40, bh - 70
d.rectangle((bx - 14, by - 46, bx + L10 + 120, by + 30), fill=NAVY + (210,))
d.line((bx, by, bx + L10, by), fill=WHITE, width=5); d.line((bx, by - 10, bx, by + 10), fill=WHITE, width=4); d.line((bx + L10, by - 10, bx + L10, by + 10), fill=WHITE, width=4)
d.text((bx, by - 42), '0', font=TS, fill=WHITE); d.text((bx + L10 - 30, by - 42), '10 km', font=TS, fill=WHITE)
nx, ny = bw - 70, 70
d.polygon([(nx, ny - 40), (nx - 18, ny + 14), (nx, ny + 2), (nx + 18, ny + 14)], fill=WHITE); d.text((nx - 9, ny + 18), 'N', font=TB, fill=WHITE)

# ---------- canvas ----------
CW, CH = 3600, 2180
cv = Image.new('RGB', (CW, CH), (11, 17, 32)); c = ImageDraw.Draw(cv)
c.rectangle((0, 0, CW, 170), fill=NAVY); c.rectangle((0, 168, CW, 172), fill=LIME)
logo = Image.open(f'{OUT}/sylithe_logo.png').convert('RGBA'); logo = logo.resize((int(logo.size[0] * 110 / logo.size[1]), 110))
cv.paste(logo, (60, 30), logo)
c.text((60 + logo.size[0] + 34, 30), f'{DIST} · new construction, Feb 2025 → Feb 2026', font=H1, fill=WHITE)
c.text((60 + logo.size[0] + 36, 112), 'District change sheet 01 · Kerala village built-up monitoring · rule-based method, no model training', font=T, fill=MUTE)
c.text((CW - 520, 64), f'Base imagery: Esri Wayback {LATEST[0]}', font=TS, fill=LIME)
mx, my = 50, 210
cv.paste(m.convert('RGB'), (mx, my))
# legend on map
lg = [(CA, 'Tier A · confirmed-grade new structure'), (CB, 'Tier B · likely new structure'), (CC, 'Tier C · lead (watch list)'), ((253, 230, 138), 'Built-up area 2026 (Dynamic World ≥ 0.35)'), (LIME, 'District boundary')]
lx, ly = mx + 30, my + 30
c.rectangle((lx - 18, ly - 16, lx + 600, ly + len(lg) * 44 + 4), fill=(11, 17, 32))
for i, (col, txt) in enumerate(lg):
    yy = ly + i * 44
    if i < 3: c.ellipse((lx, yy + 4, lx + 24, yy + 28), fill=col, outline=WHITE, width=2)
    else: c.rectangle((lx, yy + 6, lx + 24, yy + 26), fill=col)
    c.text((lx + 40, yy), txt, font=TS, fill=WHITE)

# ---------- metrics panel ----------
px0 = mx + bw + 50; pw = CW - px0 - 50; py = 210
c.rectangle((px0, py, px0 + pw, CH - 40), fill=NAVY)
x = px0 + 44; y = py + 36
tiers = collections.Counter(s_['tier'] for s_ in sites)
ha = sum(float(s_['area_m2']) for s_ in sites if s_['tier'] in ('A', 'B')) / 1e4
c.text((x, y), 'What we found', font=H2, fill=LIME); y += 64
for val, lab, col in [(tiers['A'], 'Tier A sites', CA), (tiers['B'], 'Tier B sites', CB), (tiers['C'], 'Tier C leads', CC)]:
    c.ellipse((x, y + 26, x + 22, y + 48), fill=col); c.text((x + 40, y), f'{val}', font=BIG, fill=WHITE); c.text((x + 230, y + 30), lab, font=T, fill=MUTE); y += 92
c.text((x, y), f'{ha:.1f} ha', font=MID, fill=WHITE); c.text((x + 230, y + 12), 'new built area (A + B)', font=T, fill=MUTE); y += 70
vab = len({s_['village_code'] for s_ in sites if s_['tier'] in ('A', 'B') and s_['village'] != '(town)'})
twn = sum(1 for s_ in sites if s_['tier'] in ('A', 'B') and s_['village'] == '(town)')
c.text((x, y), f'{vab} of 61', font=MID, fill=WHITE); c.text((x + 230, y + 12), f'villages with A/B sites (+{twn} in towns)', font=T, fill=MUTE); y += 86
c.line((x, y, px0 + pw - 44, y), fill=(51, 65, 85), width=2); y += 26
c.text((x, y), 'Funnel', font=H2, fill=LIME); y += 58
fun = [(13900, 'raw candidates (≥ 2 signals, ≥ 400 m²)'), (245, 'passed persistence (A + B + C)'), (67, 'Tier A + B')]
for v, lab in fun:
    w_ = max(10, int((pw - 100) * math.log10(v) / math.log10(13900)))
    c.rectangle((x, y, x + w_, y + 30), fill=GREEN if v != 67 else LIME); c.text((x + w_ + 14 if w_ < pw - 330 else x + 10, y - 1), f'{v:,}', font=TB, fill=WHITE if v != 67 or w_ < pw - 330 else NAVY)
    c.text((x, y + 34), lab, font=TS, fill=MUTE); y += 82
c.line((x, y, px0 + pw - 44, y), fill=(51, 65, 85), width=2); y += 26
c.text((x, y), 'Top villages by new A + B area', font=H2, fill=LIME); y += 58
vr = sorted(csv.DictReader(open(f'{OUT}/village_ranking.csv')), key=lambda v: -float(v['new_ha_AB']))[:5]
mxha = float(vr[0]['new_ha_AB']) or 1
for v in vr:
    c.text((x, y), v['village'], font=T, fill=WHITE)
    w_ = int(300 * float(v['new_ha_AB']) / mxha); c.rectangle((x + 330, y + 8, x + 330 + w_, y + 28), fill=LIME)
    c.text((x + 345 + w_, y), f"{float(v['new_ha_AB']):.2f} ha · {v['terrain']}", font=TS, fill=MUTE); y += 42
y += 10; c.line((x, y, px0 + pw - 44, y), fill=(51, 65, 85), width=2); y += 26
c.text((x, y), 'Imagery and dates', font=H2, fill=LIME); y += 56
for line in [f'Base map: Esri World Imagery Wayback, release {LATEST[0]}',
             f'  district captures {dates[0][:7]} → {dates[-1][:7]} (median {dates[len(dates)//2]})',
             'Change: Sentinel-2 + Dynamic World, Feb 2025 vs Feb 2026',
             '  34 scenes each, 1–26 Feb; February is the only month clear',
             '  in all 14 districts (CHIRPS rain + cloud test, 2021–24)',
             'Radar: Sentinel-1 VV/VH, every month Apr 2024 → Nov 2026',
             'Baseline noise: Feb 2021–2024, per pixel']:
    c.text((x, y), line, font=TS, fill=WHITE if not line.startswith('  ') else MUTE); y += 33
y += 10; c.line((x, y, px0 + pw - 44, y), fill=(51, 65, 85), width=2); y += 26
c.text((x, y), 'Accuracy status', font=H2, fill=LIME); y += 56
for line in ['Precision: first look at 17 sites → 7 real, 2 not, 8 unclear',
             'Recall: low. 8 random 500 m cells held ~24 new buildings',
             '  on Wayback; none were caught. Sites < 400 m² (single',
             '  houses) and infill next to existing roofs are missed.',
             'Backtest 2022→23 and the 200-site sample: not yet run.']:
    c.text((x, y), line, font=TS, fill=WHITE if not line.startswith('  ') else MUTE); y += 33

# ---------- dated high-res insets ----------
imgs = {r_['site_id']: r_ for r_ in json.load(open(f'{OUT}/site_images.json'))}
vis = json.load(open(f'{OUT}/visual_check_claude.json'))
good = [sid for sid, v in vis.items() if v['label'] in ('new building', 'under construction') and imgs.get(sid, {}).get('wb_after')]
pick = sorted(good, key=lambda sid: (not imgs[sid].get('wb_after_covers_change'), sid))[:4]
iy = my + bh + 30; c.text((mx, iy), 'Verified on 0.3 m imagery: before → after (capture dates on each image)', font=H2, fill=WHITE); iy += 56
cellw = (bw - 3 * 30) // 4; ih = CH - iy - 40; tw = min((cellw - 10) // 2, ih - 40)
byid = {s_['site_id']: s_ for s_ in sites}
for k, sid in enumerate(pick):
    x0_ = mx + k * (cellw + 30)
    for j, t in enumerate(('before', 'after')):
        im = Image.open(f"{OUT}/images/{imgs[sid]['wb_' + t]['file']}").convert('RGB').resize((tw, tw), Image.LANCZOS)
        cv.paste(im, (x0_ + j * (tw + 10), iy))
    s_ = byid[sid]; c.text((x0_, iy + tw + 6), f"Tier {s_['tier']} · {s_['village']} · {int(float(s_['area_m2']))} m² · {vis[sid]['label']}", font=TS, fill=LIME)
    c.text((x0_, iy + tw + 34), f"captured {imgs[sid]['wb_before']['date']} → {imgs[sid]['wb_after']['date']}" + ('' if imgs[sid].get('wb_after_covers_change') else ' (before radar change month)'), font=TS, fill=WHITE)
cv.save(f'{OUT}/ernakulam_district_sheet.png', optimize=True)
cv.resize((CW // 2, CH // 2), Image.LANCZOS).save(f'{OUT}/ernakulam_district_sheet_preview.jpg', quality=88)
print('saved', pick, dates[0], dates[-1])
