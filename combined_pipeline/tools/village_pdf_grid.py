"""Per-village PDF: one page per NEW / CLR / RENO patch with Esri Wayback 2025 (before) vs 2026 (after) side by side,
both overlaid with the 300 m2 grid (fixed UTM 43N squares, side 17.32 m).
  - thin white lines: 300 m2 grid over the whole view box
  - light fill in the label colour: grid squares of the patch (where the satellite saw change)
  - stronger outline: squares of the brightest 30 % of the patch's 10 m pixels (the roof / cleared spot)
Page 1 = village summary. Run inside OUT_DIR. Usage: python village_pdf_grid.py <village_code> <out_dir>"""
import os, sys, csv, json, math, datetime
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('OUT_DIR', os.getcwd())
import wb, wayback_pick as K
from cells_300 import to_utm, from_utm, S
CODE, OUTD = sys.argv[1], sys.argv[2]; os.makedirs(OUTD, exist_ok=True)
PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); TOP = 0.30; CHIP = 640; VIEW = 420
FONT = '/System/Library/Fonts/HelveticaNeue.ttc'; F = lambda s, b=0: ImageFont.truetype(FONT, s, index=1 if b else 0)
LAB = {'NEW': ('New building / roof', (214, 32, 32)), 'CLR': ('Cleared plot / under construction', (255, 140, 0)),
       'RENO': ('Roof repaint / renovation of an existing building', (33, 102, 172)), 'NC': ('No construction (no real change)', (120, 120, 120)),
       'VEG': ('Vegetation / crop change only', (60, 160, 60)), 'NOIMG': ('No usable 2026 image - not judged', (40, 40, 40))}
ORDER = ['NEW', 'CLR', 'RENO', 'NC', 'VEG', 'NOIMG']
TAGC = {'TP': ('True positive', 'kept by model, real construction', (26, 152, 80)), 'FP': ('False positive', 'kept by model, not construction', (197, 27, 125)),
        'FN': ('False negative', 'dropped by model, real construction', (33, 102, 172)), 'TN': ('True negative', 'dropped by model, not construction', (127, 127, 127))}
def tagof(pid, b, L, key):
    if L == 'NOIMG': return None
    con = L in ('NEW', 'CLR'); kept = True if b == 'B' else (scC.get(pid, 0) >= 0.70 if key == 'v4' else scA.get(pid, 0) >= 0.48)
    return ('TP' if con else 'FP') if kept else ('FN' if con else 'TN')

lab = {r['id']: r for r in csv.DictReader(open('labels.csv'))}
scA = {r['id']: float(r['score']) for r in csv.DictReader(open('scores_A.csv'))}
scC = {r['id']: float(r['score_core']) for r in csv.DictReader(open('scores_A_core.csv'))}
scB = {r['id']: (float(r['bscore']), r['btier']) for r in csv.DictReader(open('scores_B.csv'))} if os.path.exists('scores_B.csv') else {}
pxv = {}
for r in csv.DictReader(open('pixel_features_A.csv')): pxv.setdefault(r['id'], []).append((float(r['lon']), float(r['lat']), float(r['bright_26'])))
for r in csv.DictReader(open('pixels_B.csv')): pxv.setdefault(r['id'], []).append((float(r['lon']), float(r['lat']), float(r['value'])))
items = [(f, 'A') for f in json.load(open('dw_patches.geojson'))['features'] if str(f['properties']['village_code']) == CODE] + \
        [(f, 'B') for f in json.load(open('infill_patches.geojson'))['features'] if str(f['properties']['village_code']) == CODE]
VNAME = str(items[0][0]['properties']['village'])
VF = next(f for f in json.load(open(f'{PKG}/data/kerala_villages.geojson'))['features'] if str(f['properties']['VILLAGE_CODE']) == CODE)
DIST = VF['properties'].get('DISTRICT_NAME', ''); TALUK = VF['properties'].get('SUB_DISTRICT_NAME', '')
allL = {}
for f, b in items: allL[lab.get(f['properties']['id'], {}).get('label', 'NOIMG')] = allL.get(lab.get(f['properties']['id'], {}).get('label', 'NOIMG'), 0) + 1
items = sorted([(f, b) for f, b in items if lab.get(f['properties']['id'], {}).get('label') in LAB],
               key=lambda t: (ORDER.index(lab[t[0]['properties']['id']]['label']), -float(t[0]['properties']['area_m2'])))


def cell(lon, lat):
    e, n = to_utm(lat, lon); return math.floor(e / S), math.floor(n / S)
def sq(i, j): return [(lo, la) for la, lo in (from_utm(e, n) for e, n in ((i * S, j * S), ((i + 1) * S, j * S), ((i + 1) * S, (j + 1) * S), (i * S, (j + 1) * S)))]
def unproj(px_, py_, z):
    n = 256 * 2 ** z; return px_ / n * 360 - 180, math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * py_ / n))))


def fetch(f):
    pid = f['properties']['id']; P = pxv[pid]; lon = sum(p[0] for p in P) / len(P); lat = sum(p[1] for p in P) / len(P)
    z = 18
    cx, cy = wb.txy(lon, lat, z); w, n = unproj(cx - CHIP / 2, cy - CHIP / 2, z); e, s = unproj(cx + CHIP / 2, cy + CHIP / 2, z); out = {}
    for yr, args in (('2025', ('2025-02-15', '2024-12-01', '2025-04-30', K.C25)), ('2026', ('2026-02-15', '2025-12-01', '2026-04-30', K.C26))):
        rel, fb = K.choose(lon, lat, *args)
        if not rel: continue
        try: out[yr] = (rel[0], fb, wb.chip(rel[1], lon, lat, {'type': 'Polygon', 'coordinates': [[[lon, lat], [lon, lat]]]}, z, size=CHIP).convert('RGB'))
        except Exception: pass
    return pid, (n, s, e, w, z, lon, lat, out)


with ThreadPoolExecutor(8) as ex: CH = dict(ex.map(fetch, [f for f, _ in items]))


def overlay(im, box, cells, roof, col):
    n, s, e, w = box; W, H = im.size; X = lambda lo, la: ((lo - w) / (e - w) * W, (n - la) / (n - s) * H)
    base = im.convert('RGBA'); lay = Image.new('RGBA', base.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    # grid over the whole view box
    i0, j0 = cell(w, s); i1, j1 = cell(e, n)
    for i in range(i0 - 1, i1 + 2):
        for j in range(j0 - 1, j1 + 2): d.polygon([X(*p) for p in sq(i, j)], outline=(255, 255, 255, 70))
    for i, j in cells: d.polygon([X(*p) for p in sq(i, j)], fill=col + (48,), outline=col + (190,), width=2)
    for i, j in roof: d.polygon([X(*p) for p in sq(i, j)], fill=col + (40,), outline=col + (255,), width=4)
    return Image.alpha_composite(base, lay).convert('RGB')


PW, PH = 2339, 1654  # A4 landscape at 200 dpi
def header(d, title, sub):
    d.rectangle((0, 0, PW, 120), fill=(24, 33, 48)); d.text((60, 26), title, font=F(46, 1), fill='white'); d.text((60, 82), sub, font=F(24), fill=(200, 210, 225))


pages = []; cnt = {k: [0, 0.0, 0] for k in ORDER}; tcount = {k: {t: 0 for t in TAGC} for k in ('v4', 'old')}
for idx, (f, b) in enumerate(items, 1):
    p = f['properties']; pid = p['id']; L = lab[pid]['label']; note = lab[pid].get('note', '') or ''; col = LAB[L][1]
    n, s, e, w, z, lon, lat, ov = CH[pid]; P = pxv[pid]
    cells = sorted({cell(x, y) for x, y, _ in P}); roof = sorted({cell(x, y) for x, y, _ in sorted(P, key=lambda t: -t[2])[:max(1, round(len(P) * TOP))]})
    cnt[L][0] += 1; cnt[L][1] += float(p['area_m2']); cnt[L][2] += len(cells)
    pg = Image.new('RGB', (PW, PH), 'white'); d = ImageDraw.Draw(pg)
    header(d, f'{VNAME} · {pid}', f'{DIST} district · {TALUK} taluk · new built-up 2025 to 2026 · page {idx + 1} of {len(items) + 1}')
    d.rectangle((60, 150, 330, 210), fill=col); d.text((80, 158), L, font=F(40, 1), fill='white'); d.text((350, 160), LAB[L][0], font=F(32, 1), fill=(30, 30, 30))
    tg = tagof(pid, b, L, 'v4'); tgo = tagof(pid, b, L, 'old')
    for k_ in ('v4', 'old'):
        t_ = tagof(pid, b, L, k_)
        if t_: tcount[k_][t_] += 1
    if tg:
        d.rounded_rectangle((1500, 146, 1640, 214), 14, fill=TAGC[tg][2]); d.text((1520, 154), tg, font=F(44, 1), fill='white')
        d.text((1660, 150), f'{TAGC[tg][0]} (v4)', font=F(30, 1), fill=TAGC[tg][2]); d.text((1660, 186), TAGC[tg][1] + (f' · old setting: {tgo}' if tgo != tg else ''), font=F(22), fill=(80, 80, 80))
    else: d.text((1500, 160), 'Not evaluated (no 2026 image)', font=F(30, 1), fill=(80, 80, 80))
    m = (CHIP - VIEW) // 2; IMW = 1080; y0 = 290
    for k, yr in enumerate(('2025', '2026')):
        x0 = 60 + k * (IMW + 60)
        if yr in ov:
            dt, fb, im = ov[yr]; im = overlay(im, (n, s, e, w), cells, roof, col).crop((m, m, m + VIEW, m + VIEW)).resize((IMW, IMW), Image.LANCZOS)
            pg.paste(im, (x0, y0)); d.rectangle((x0, y0, x0 + IMW, y0 + IMW), outline=(40, 40, 40), width=2)
            d.text((x0, y0 - 46), f"Wayback {yr} · {'before' if yr == '2025' else 'after'} · {dt}" + ('  (outside Dec–Apr)' if fb else ''), font=F(30, 1), fill=(200, 30, 30) if fb else (20, 20, 20))
        else:
            d.rectangle((x0, y0, x0 + IMW, y0 + IMW), outline=(150, 150, 150), width=2); d.text((x0 + 40, y0 + 500), f'No Wayback {yr} image', font=F(34), fill=(120, 120, 120))
    pg2 = Image.new('RGB', (PW, PH + 420), 'white'); pg2.paste(pg, (0, 0)); d = ImageDraw.Draw(pg2); ty = y0 + IMW + 40
    if b == 'A':
        sc = f'Branch A (open land, Dynamic World) · v4 bright-core score {scC.get(pid, 0):.2f} ({"kept" if scC.get(pid, 0) >= 0.70 else "below 0.70"}) · old score {scA.get(pid, 0):.2f}'
    else:
        sc = f'Branch B (infill among houses, Sentinel-2 brightness) · B score {scB.get(pid, (0, "-"))[0]:.2f} · {scB.get(pid, (0, "-"))[1]} · all Branch B patches kept'
    lines = [('Seen on Wayback', note or '-'), ('Model', sc),
             ('Area', f"{float(p['area_m2']):,.0f} m² · {len(cells)} grid squares of 300 m² (light fill) · {len(roof)} strongest-change squares (bold outline)"),
             ('Location', f'{lat:.6f} N, {lon:.6f} E  ·  Google Maps: https://maps.google.com/?q={lat:.6f},{lon:.6f}')]
    for a, v in lines:
        d.text((60, ty), a, font=F(26, 1), fill=(90, 90, 90)); d.text((330, ty), v, font=F(26), fill=(20, 20, 20)); ty += 44
    d.rectangle((60, ty + 10, 100, ty + 40), fill=tuple(int(255 - (255 - c) * 0.3) for c in col), outline=col); d.text((115, ty + 10), 'patch squares (satellite change)', font=F(22), fill=(60, 60, 60))
    d.rectangle((520, ty + 10, 560, ty + 40), outline=col, width=4); d.text((575, ty + 10), 'roof / cleared spot (strongest change)', font=F(22), fill=(60, 60, 60))
    d.rectangle((1010, ty + 10, 1050, ty + 40), outline=(160, 160, 160), width=1); d.text((1065, ty + 10), '300 m² grid square (17.3 × 17.3 m)', font=F(22), fill=(60, 60, 60))
    pages.append(pg2.crop((0, 0, PW, ty + 80)).resize((PW, int((ty + 80) * PW / PW))))

# cover
cv = Image.new('RGB', (PW, PH), 'white'); d = ImageDraw.Draw(cv)
header(d, f'{VNAME} – new built-up 2025 to 2026', f'{DIST} district · {TALUK} taluk · village code {CODE} · Esri Wayback before / after with 300 m² grid')
y = 190; d.text((60, y), 'All patches in this report (one page each, both branches)', font=F(36, 1), fill=(20, 20, 20)); y += 70
for k in ORDER:
    c = cnt[k]; d.rectangle((60, y, 110, y + 44), fill=LAB[k][1]); d.text((130, y), f'{k} – {LAB[k][0]}', font=F(32, 1), fill=(20, 20, 20))
    d.text((1250, y), f'{c[0]} sites · {c[1] / 1e4:.2f} ha · {c[2]} grid squares', font=F(32), fill=(20, 20, 20)); y += 70
y += 30; d.line((60, y, PW - 60, y), fill=(200, 200, 200), width=2); y += 30
d.text((60, y), 'All detected patches in the village (both branches)', font=F(30, 1), fill=(20, 20, 20)); y += 56
d.text((60, y), '   ·   '.join(f'{k} {v}' for k, v in sorted(allL.items(), key=lambda t: -t[1])), font=F(28), fill=(60, 60, 60)); y += 70
d.text((60, y), 'Evaluation (construction = NEW + CLR; Branch B keeps every patch)', font=F(30, 1), fill=(20, 20, 20)); y += 52
for k_, nm_ in (('v4', 'v4: Branch A bright-core score >= 0.70'), ('old', 'old: Branch A whole-patch score >= 0.48')):
    c_ = tcount[k_]; pr = c_['TP'] / max(c_['TP'] + c_['FP'], 1); rc = c_['TP'] / max(c_['TP'] + c_['FN'], 1)
    d.text((60, y), nm_, font=F(27, 1 if k_ == 'v4' else 0), fill=(20, 20, 20)); x_ = 720
    for t_ in TAGC:
        d.rounded_rectangle((x_, y - 2, x_ + 64, y + 36), 8, fill=TAGC[t_][2]); d.text((x_ + 8, y), t_, font=F(26, 1), fill='white'); d.text((x_ + 76, y), str(c_[t_]), font=F(27), fill=(20, 20, 20)); x_ += 190
    d.text((x_ + 20, y), f'precision {pr:.2f} · recall {rc:.2f}', font=F(27, 1), fill=(20, 20, 20)); y += 52
y += 30
for s in ['How to read a page',
          '• Left: Esri Wayback image before (Jan–Apr 2025). Right: Esri Wayback image after (Dec 2025–Apr 2026). Same view, same scale.',
          '• Thin white lines: 300 m² grid (17.3 × 17.3 m squares, fixed UTM 43N grid).',
          '• Light coloured squares: grid squares where the satellite saw change (the detected patch).',
          '• Bold outlined squares: strongest change = brightest new roof or cleared spot.',
          '• NEW = new building · CLR = cleared plot / under construction · RENO = roof repainted · NC = no change · VEG = trees / crop only.',
          '• Tag (top right): TP / FP / FN / TN for construction at the v4 setting (Branch A kept if score >= 0.70, Branch B always kept).',
          '• Labels: visual check of every patch on Esri Wayback. Branch A = open land (Dynamic World); Branch B = infill among houses (Sentinel-2).',
          '• Satellite data is 10 m, so a square can sit a few metres off the roof edge.']:
    d.text((60, y), s, font=F(30, 1) if s == 'How to read a page' else F(27), fill=(20, 20, 20)); y += 50
d.text((60, PH - 60), f'Generated {datetime.date.today()}', font=F(22), fill=(140, 140, 140))
fn = f"{OUTD}/{DIST}_{VNAME.replace(' ', '_').replace('(', '').replace(')', '')}_patches.pdf"
cv.save(fn, 'PDF', resolution=200, save_all=True, append_images=pages)
print(fn, f'{os.path.getsize(fn) / 1e6:.1f} MB', 'pages', len(pages) + 1, {k: v[0] for k, v in cnt.items()})
