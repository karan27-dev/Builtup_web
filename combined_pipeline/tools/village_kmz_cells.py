"""New construction KMZ for ONE village: every NEW and CLR site (visual label, both branches, any score),
coloured on 300 m2 cells (side 17.32 m, fixed UTM 43N grid) placed on the roof / cleared spot.

Which cells: the patch's strongest 10 m change pixels = brightest roof pixels.
  Branch A: top 30 % of the patch pixels by Sentinel-2 brightness 2026 (pixel_features_A.csv), at least 1 pixel
  Branch B: top 30 % by brightness-change z-score (pixels_B.csv), at least 1 pixel
  -> the 300 m2 cells holding those pixel centres. NEW = red, CLR = orange.
Each site folder also has the patch outline (white), a popup (label, branch, score, area, Wayback dates, card)
and Wayback before / after images (switched off).
Run inside OUT_DIR. Usage: python village_kmz_cells.py <village_code> [out_dir]"""
import os, sys, csv, json, math, zipfile, html, datetime, io
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('OUT_DIR', os.getcwd())
import wb, wayback_pick as K
from cells_300 import to_utm, from_utm, S
CODE = sys.argv[1]; OUT = sys.argv[2] if len(sys.argv) > 2 else 'kmz'; TOP = 0.30
os.makedirs(OUT, exist_ok=True); E = html.escape; CHIP = 512
PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COL = {'NEW': ('New building', 'New building / roof not there in 2025', 'c82020e6', 'ff1010d0'),
       'CLR': ('Cleared plot / under construction', 'Land cleared or construction under way', 'c8008cff', 'ff0070e0')}

lab = {r['id']: r for r in csv.DictReader(open('labels.csv'))}
scA = {r['id']: float(r['score']) for r in csv.DictReader(open('scores_A.csv'))}
scC = {r['id']: float(r['score_core']) for r in csv.DictReader(open('scores_A_core.csv'))} if os.path.exists('scores_A_core.csv') else {}
scB = {r['id']: (float(r['bscore']), r['btier']) for r in csv.DictReader(open('scores_B.csv'))} if os.path.exists('scores_B.csv') else {}
px = {}
for r in csv.DictReader(open('pixel_features_A.csv')): px.setdefault(r['id'], []).append((float(r['lon']), float(r['lat']), float(r['bright_26'])))
for r in csv.DictReader(open('pixels_B.csv')): px.setdefault(r['id'], []).append((float(r['lon']), float(r['lat']), float(r['value'])))
items = [(f, 'A') for f in json.load(open('dw_patches.geojson'))['features'] if str(f['properties']['village_code']) == CODE] + \
        [(f, 'B') for f in json.load(open('infill_patches.geojson'))['features'] if str(f['properties']['village_code']) == CODE]
VNAME = str(items[0][0]['properties']['village'])
items = [(f, b) for f, b in items if lab.get(f['properties']['id'], {}).get('label') in COL]
vgeom = next(f['geometry'] for f in json.load(open(f'{PKG}/data/kerala_villages.geojson'))['features'] if f['properties']['VILLAGE_CODE'] == CODE)


def rings(g): return [p[0] for p in (g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']])]
def cen(g):
    P = [c for r in rings(g) for c in r]; return sum(x for x, _ in P) / len(P), sum(y for _, y in P) / len(P)
def crd(r): return ' '.join(f'{x:.7f},{y:.7f},0' for x, y in r)
def poly(r): return f'<Polygon><outerBoundaryIs><LinearRing><coordinates>{crd(r)}</coordinates></LinearRing></outerBoundaryIs></Polygon>'
def unproj(px_, py_, z):
    n = 256 * 2 ** z; return px_ / n * 360 - 180, math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * py_ / n))))


def roof_cells(pid):
    P = sorted(px.get(pid, []), key=lambda t: -t[2]); k = max(1, round(len(P) * TOP)); cells = set()
    for lon, lat, _ in P[:k]:
        e, n = to_utm(lat, lon); cells.add((math.floor(e / S), math.floor(n / S)))
    out = []
    for i, j in sorted(cells):
        c = [from_utm(e, n) for e, n in ((i * S, j * S), ((i + 1) * S, j * S), ((i + 1) * S, (j + 1) * S), (i * S, (j + 1) * S), (i * S, j * S))]
        out.append([(lo, la) for la, lo in c])
    return out, len(P), k


def chips(f):
    pid = f['properties']['id']; lon, lat = cen(f['geometry']); a = float(f['properties']['area_m2']); z = 18 if a < 6000 else 17
    cx, cy = wb.txy(lon, lat, z); x0, y0 = cx - CHIP / 2, cy - CHIP / 2
    w, n = unproj(x0, y0, z); e, s = unproj(x0 + CHIP, y0 + CHIP, z); out = []
    for nm, args in [('before', ('2025-02-15', '2024-12-01', '2025-04-30', K.C25)), ('after', ('2026-02-15', '2025-12-01', '2026-04-30', K.C26))]:
        rel, fb = K.choose(lon, lat, *args)
        if not rel: continue
        try: im = wb.chip(rel[1], lon, lat, {'type': 'Polygon', 'coordinates': [[[lon, lat], [lon, lat]]]}, z, size=CHIP)
        except Exception: continue
        bio = io.BytesIO(); im.save(bio, 'JPEG', quality=82); out.append((nm, rel[0], fb, bio.getvalue(), (n, s, e, w)))
    return pid, out


with ThreadPoolExecutor(8) as ex: CH = dict(ex.map(chips, [f for f, _ in items]))
sty = ''.join(f'<Style id="c_{l}"><LineStyle><color>ffffffff</color><width>1.2</width></LineStyle><PolyStyle><color>{fl}</color></PolyStyle></Style>'
              f'<Style id="p_{l}"><LineStyle><color>{ln}</color><width>2</width></LineStyle><PolyStyle><fill>0</fill></PolyStyle>'
              f'<IconStyle><color>{ln}</color><scale>0.9</scale><Icon><href>http://maps.google.com/mapfiles/kml/shapes/placemark_circle.png</href></Icon></IconStyle>'
              f'<LabelStyle><scale>0.8</scale></LabelStyle></Style>' for l, (_, _, fl, ln) in COL.items())
sty += ('<Style id="ol"><LineStyle><color>b0ffffff</color><width>1.2</width></LineStyle><PolyStyle><fill>0</fill></PolyStyle></Style>'
        '<Style id="vb"><LineStyle><color>ff00ffff</color><width>3</width></LineStyle><PolyStyle><fill>0</fill></PolyStyle></Style>')

files = []; grp = {l: [] for l in COL}; tot = {l: [0, 0.0, 0] for l in COL}
for f, b in items:
    p = f['properties']; pid = p['id']; L = lab[pid]['label']; note = lab[pid].get('note', '') or ''; g = f['geometry']; lon, lat = cen(g)
    cells, npx, k = roof_cells(pid); area = float(p['area_m2'])
    tot[L][0] += 1; tot[L][1] += area; tot[L][2] += len(cells)
    caps = {c[0]: c for c in CH.get(pid, [])}
    if b == 'A':
        sc = f"old {scA.get(pid, float('nan')):.2f}" + (f" · v4 core {scC[pid]:.2f} ({'kept' if scC[pid] >= 0.70 else 'below 0.70'})" if pid in scC else '')
    else:
        sc = f"B score {scB[pid][0]:.2f} · {scB[pid][1]}" if pid in scB else 'Branch B (no score)'
    rows = [('Site', pid), ('Label', f'<b>{L} - {COL[L][0]}</b>'), ('Meaning', COL[L][1]), ('Seen on Wayback', E(note) or '-'),
            ('Branch', 'A - open land (Dynamic World)' if b == 'A' else 'B - infill among houses (Sentinel-2 brightness)'), ('Model score', sc),
            ('Patch area', f'{int(area):,} m²'), ('Coloured 300 m² cells', f'{len(cells)} ({len(cells) * 300:,} m²) = cells of the brightest {k} of {npx} 10 m pixels'),
            ('Wayback before', caps['before'][1] + (' (outside Dec-Apr)' if caps['before'][2] else '') if 'before' in caps else 'n/a'),
            ('Wayback after', caps['after'][1] + (' (outside Dec-Apr)' if caps['after'][2] else '') if 'after' in caps else 'n/a'),
            ('Location', f'{lat:.6f}, {lon:.6f}')]
    tbl = ''.join(f'<tr><td style="color:#555;padding:2px 10px 2px 0;white-space:nowrap">{a}</td><td>{v}</td></tr>' for a, v in rows)
    pair = ''.join(f'<td style="text-align:center;padding:2px"><b>{"2025 (before)" if c[0] == "before" else "2026 (after)"}</b> · {c[1]}{" *" if c[2] else ""}<br>'
                   f'<img src="files/{pid}_{c[0]}.jpg" width="315" height="315"></td>' for c in (caps.get('before'), caps.get('after')) if c)
    img = f'<table style="margin-top:6px"><tr>{pair}</tr></table>' if pair else ''
    if os.path.exists(f'cards/{pid}.jpg'): img += f'<br><small>Detection card (with patch outline and 10 m pixels):</small><br><img src="files/{pid}_card.jpg" width="640">'; files.append((f'cards/{pid}.jpg', f'files/{pid}_card.jpg'))
    desc = f'<![CDATA[<div style="font-family:Arial;font-size:12px;width:650px"><table>{tbl}</table>{img}</div>]]>'
    ov = ''
    for nm, d, fb, data, (n, s, e, w) in CH.get(pid, []):
        fn = f'files/{pid}_{nm}.jpg'; files.append((data, fn))
        ov += (f'<GroundOverlay><name>Wayback {nm} {d}{" *" if fb else ""}</name><visibility>0</visibility><drawOrder>{1 if nm == "before" else 2}</drawOrder>'
               f'<Icon><href>{fn}</href></Icon><LatLonBox><north>{n:.8f}</north><south>{s:.8f}</south><east>{e:.8f}</east><west>{w:.8f}</west></LatLonBox></GroundOverlay>')
    name = f'{L} · {pid} · {len(cells) * 300} m²'
    xml = (f'<Folder><name>{name}</name><open>0</open>'
           f'<Placemark><name>{name}</name><styleUrl>#p_{L}</styleUrl><description>{desc}</description><Point><coordinates>{lon:.7f},{lat:.7f},0</coordinates></Point></Placemark>'
           f'<Placemark><name>300 m² cells ({len(cells)})</name><styleUrl>#c_{L}</styleUrl><description>{desc}</description><MultiGeometry>{"".join(poly(c) for c in cells)}</MultiGeometry></Placemark>'
           f'<Placemark><name>patch outline</name><styleUrl>#ol</styleUrl><MultiGeometry>{"".join(poly(r) for r in rings(g))}</MultiGeometry></Placemark>{ov}</Folder>')
    grp[L].append((area, xml))

body = ''.join(f'<Folder><name>{l} - {COL[l][0]} ({len(v)} sites)</name><open>1</open>{"".join(x for _, x in sorted(v, reverse=True))}</Folder>' for l, v in grp.items())
n_all = sum(t[0] for t in tot.values()); ha = sum(t[1] for t in tot.values()) / 1e4
summary = ''.join(f'<tr><td style="background:#{COL[l][2][6:8]}{COL[l][2][4:6]}{COL[l][2][2:4]};width:18px"></td><td><b>{l}</b> {COL[l][0]}</td><td>{t[0]} sites</td><td>{t[1] / 1e4:.2f} ha</td><td>{t[2]} cells ({t[2] * 300 / 1e4:.2f} ha)</td></tr>' for l, t in tot.items())
info = (f'<![CDATA[<div style="font-family:Arial;font-size:12px;width:600px"><h3 style="margin:0">{E(VNAME)} - new construction 2025 to 2026</h3>'
        f'Every site visually checked on Esri Wayback (before ~Feb 2025, after ~Jan-Apr 2026). Both branches, any model score.<br><br>'
        f'<table cellpadding="4">{summary}<tr><td></td><td><b>Total</b></td><td><b>{n_all} sites</b></td><td><b>{ha:.2f} ha</b></td><td></td></tr></table><br>'
        f'Coloured squares = 300 m² cells (17.3 m) over the brightest change pixels of each site, i.e. the new roof or cleared spot. '
        f'White line = full detected patch. Sentinel-2 is 10 m, so a cell can sit a few metres off the roof edge. '
        f'Tick "Wayback before / after" inside a site folder to see the imagery. Generated {datetime.date.today()}.</div>]]>')
doc = (f'<?xml version="1.0" encoding="UTF-8"?><kml xmlns="http://www.opengis.net/kml/2.2"><Document><name>{E(VNAME)} - new construction (NEW + CLR)</name>'
       f'<open>1</open><description>{info}</description>{sty}'
       f'<Placemark><name>{E(VNAME)} village boundary</name><styleUrl>#vb</styleUrl><description>{info}</description><MultiGeometry>{"".join(poly(r) for r in rings(vgeom))}</MultiGeometry></Placemark>{body}</Document></kml>')
fn = f"{OUT}/{VNAME.replace(' ', '_').replace('(', '').replace(')', '')}_new_construction.kmz"
with zipfile.ZipFile(fn, 'w', zipfile.ZIP_DEFLATED) as z:
    z.writestr('doc.kml', doc)
    for src, dst in files:
        if isinstance(src, bytes): z.writestr(dst, src)
        else: z.write(src, dst)
print(fn, f'{os.path.getsize(fn) / 1e6:.1f} MB', {l: (t[0], round(t[1] / 1e4, 2), t[2]) for l, t in tot.items()})
