"""Village KMZ in the Ernakulam pilot style (s71_plain_kmz.py), with every patch drawn on the 300 m2 grid.

Grid: fixed UTM 43N squares of 300 m2 (side 17.32 m). A patch = all grid squares holding one of its 10 m pixels,
so its outline is a squared staircase. Layers:
  1. Village boundary
  2. Patches on the 300 m2 grid, coloured by score tier (A: v4 bright-core score, B: Branch B logistic score)
  3. New built-up cells: NEW (red) / CLR (orange) squares on the roof / cleared spot = squares of the
     brightest 30 % of the patch's 10 m pixels (A: S2 brightness 2026, B: brightness-change z)
  4. Validation pins TP / FP / FN / TN (radio: v4 = A core >= 0.70, old = A whole-patch >= 0.48; B always kept)
  5. Esri Wayback 2025 (before) / 2026 (after) imagery per patch (radio, shown when zoomed in)
Click any patch, square or pin: scores, labels, DW / brightness values and Wayback 2025 vs 2026 side by side.
Run inside OUT_DIR. Usage: python village_kmz_grid.py <village_code> <out_dir>"""
import os, sys, csv, json, math, zipfile, html, io, base64
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('OUT_DIR', os.getcwd())
import wb, wayback_pick as K
from cells_300 import to_utm, from_utm, S
CODE, OUTD = sys.argv[1], sys.argv[2]; os.makedirs(OUTD, exist_ok=True)
PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); E = html.escape; TOP = 0.30; CHIP = 512
FONT = '/System/Library/Fonts/HelveticaNeue.ttc'; F = lambda s, b=0: ImageFont.truetype(FONT, s, index=1 if b else 0)

LAB = {'NEW': ('New building / roof', '#d62020'), 'CLR': ('Cleared plot / construction', '#ff8c00'), 'RENO': ('Roof repaint / renovation', '#2166ac'),
       'NC': ('No construction', '#9e9e9e'), 'VEG': ('Trees cut / crop change', '#4daf4a'), 'NOIMG': ('No usable 2026 image', '#000000')}
TIERS = [('TOP', 'Top (score ≥ 0.80 A · ≥ 0.60 B)', '#b2182b'), ('HIGH', 'High (0.70–0.80 A · 0.50–0.60 B)', '#ef8a62'),
         ('KEEP', 'Low (0.50–0.70 A · 0.40–0.50 B)', '#fddb6d'), ('DROP', 'Drop (< 0.50 A · < 0.40 B)', '#9e9e9e')]
OUTC = [('TP', 'True positive', 'kept · construction', '#1a9850'), ('FP', 'False positive', 'kept · not construction', '#c51b7d'),
        ('FN', 'False negative', 'dropped · construction', '#2166ac'), ('TN', 'True negative', 'dropped · not construction', '#7f7f7f')]
def kcol(h, a): h = h.lstrip('#'); return f'{a:02x}{h[4:6]}{h[2:4]}{h[0:2]}'

lab = {r['id']: r for r in csv.DictReader(open('labels.csv'))}
scA = {r['id']: float(r['score']) for r in csv.DictReader(open('scores_A.csv'))}
scC = {r['id']: float(r['score_core']) for r in csv.DictReader(open('scores_A_core.csv'))}
scB = {r['id']: (float(r['bscore']), r['btier']) for r in csv.DictReader(open('scores_B.csv'))} if os.path.exists('scores_B.csv') else {}
pxv = {}
for r in csv.DictReader(open('pixel_features_A.csv')): pxv.setdefault(r['id'], []).append((float(r['lon']), float(r['lat']), float(r['bright_26'])))
for r in csv.DictReader(open('pixels_B.csv')): pxv.setdefault(r['id'], []).append((float(r['lon']), float(r['lat']), float(r['value'])))
raw = {}
for b in 'AB':
    for r in csv.DictReader(open(f'pixels_{b}.csv')): raw.setdefault(r['id'], []).append(float(r['value']))
items = [(f, 'A') for f in json.load(open('dw_patches.geojson'))['features'] if str(f['properties']['village_code']) == CODE] + \
        [(f, 'B') for f in json.load(open('infill_patches.geojson'))['features'] if str(f['properties']['village_code']) == CODE]
VNAME = str(items[0][0]['properties']['village'])
VF = next(f for f in json.load(open(f'{PKG}/data/kerala_villages.geojson'))['features'] if str(f['properties']['VILLAGE_CODE']) == CODE)
DIST = VF['properties'].get('DISTRICT_NAME', ''); TALUK = VF['properties'].get('SUB_DISTRICT_NAME', '')


def cell(lon, lat):
    e, n = to_utm(lat, lon); return math.floor(e / S), math.floor(n / S)
def sq(i, j):
    return [(lo, la) for la, lo in (from_utm(e, n) for e, n in ((i * S, j * S), ((i + 1) * S, j * S), ((i + 1) * S, (j + 1) * S), (i * S, (j + 1) * S), (i * S, j * S)))]
def outline(cells):
    """Outer boundary of a set of grid squares -> list of rings (grid-corner index pairs)."""
    edges = {}
    for i, j in cells:
        for a, b in (((i, j), (i + 1, j)), ((i + 1, j), (i + 1, j + 1)), ((i + 1, j + 1), (i, j + 1)), ((i, j + 1), (i, j))):
            k = (min(a, b), max(a, b)); edges[k] = None if k in edges else (a, b)
    nxt = {}
    for v in edges.values():
        if v: nxt.setdefault(v[0], []).append(v[1])
    rings = []
    while nxt:
        s0 = next(iter(nxt)); ring = [s0]; cur = s0
        while True:
            nb = nxt[cur].pop()
            if not nxt[cur]: del nxt[cur]
            ring.append(nb); cur = nb
            if cur == s0 or cur not in nxt: break
        rings.append(ring)
    return [[(lo, la) for la, lo in (from_utm(i * S, j * S) for i, j in r)] for r in rings]
def crd(r): return ' '.join(f'{x:.7f},{y:.7f},0' for x, y in r)
def poly(r): return f'<Polygon><tessellate>1</tessellate><outerBoundaryIs><LinearRing><coordinates>{crd(r)}</coordinates></LinearRing></outerBoundaryIs></Polygon>'
def rings(g): return [p[0] for p in (g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']])]
def unproj(px_, py_, z):
    n = 256 * 2 ** z; return px_ / n * 360 - 180, math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * py_ / n))))


def chips(f):
    pid = f['properties']['id']; P = pxv.get(pid, []); lon = sum(p[0] for p in P) / len(P); lat = sum(p[1] for p in P) / len(P)
    z = 18 if float(f['properties']['area_m2']) < 6000 else 17
    cx, cy = wb.txy(lon, lat, z); w, n = unproj(cx - CHIP / 2, cy - CHIP / 2, z); e, s = unproj(cx + CHIP / 2, cy + CHIP / 2, z); out = {}
    for yr, args in (('2025', ('2025-02-15', '2024-12-01', '2025-04-30', K.C25)), ('2026', ('2026-02-15', '2025-12-01', '2026-04-30', K.C26))):
        rel, fb = K.choose(lon, lat, *args)
        if not rel: continue
        try: im = wb.chip(rel[1], lon, lat, {'type': 'Polygon', 'coordinates': [[[lon, lat], [lon, lat]]]}, z, size=CHIP).convert('RGB')
        except Exception: continue
        out[yr] = (rel[0] + (' *' if fb else ''), im)
    return pid, (n, s, e, w, out)


with ThreadPoolExecutor(8) as ex: CH = dict(ex.map(chips, [f for f, _ in items]))
files = {}
def put(name, im, q=80):
    b = io.BytesIO(); im.save(b, 'PNG' if name.endswith('.png') else 'JPEG', quality=q, optimize=True); files[name] = b.getvalue()


# per patch data
rows = []
for f, b in items:
    p = f['properties']; pid = p['id']; L = lab.get(pid, {}).get('label', 'NOIMG'); con = L in ('NEW', 'CLR')
    P = pxv.get(pid, []); cells = sorted({cell(x, y) for x, y, _ in P})
    top = sorted(P, key=lambda t: -t[2])[:max(1, round(len(P) * TOP))]; roof = sorted({cell(x, y) for x, y, _ in top})
    if b == 'A':
        sv = scC.get(pid, 0); tier = 'TOP' if sv >= 0.80 else 'HIGH' if sv >= 0.70 else 'KEEP' if sv >= 0.50 else 'DROP'
        kept = {'v4': sv >= 0.70, 'old': scA.get(pid, 0) >= 0.48}
    else:
        sv = scB.get(pid, (0, ''))[0]; tier = 'TOP' if sv >= 0.60 else 'HIGH' if sv >= 0.50 else 'KEEP' if sv >= 0.40 else 'DROP'
        kept = {'v4': True, 'old': True}
    oc = {k: ('TP' if con else 'FP') if v else ('FN' if con else 'TN') for k, v in kept.items()} if L != 'NOIMG' else {}
    lon = sum(x for x, _, _ in P) / len(P); lat = sum(y for _, y, _ in P) / len(P)
    rows.append(dict(f=f, b=b, pid=pid, L=L, con=con, cells=cells, roof=roof, tier=tier, sv=sv, oc=oc, lon=lon, lat=lat))
for r in rows:
    n, s, e, w, ov = CH[r['pid']]
    for yr, (d, im) in ov.items(): put(f'img/{r["pid"]}_{yr}.jpg', im, 78)


def thumb(pid, yr):
    ov = CH[pid][4]
    if yr not in ov: return ''
    im = ov[yr][1].copy(); n, s, e, w = CH[pid][:4]; W, H = im.size; d = ImageDraw.Draw(im)
    r = next(x for x in rows if x['pid'] == pid)
    for ring in outline(r['cells']): d.line([((x - w) / (e - w) * W, (n - y) / (n - s) * H) for x, y in ring], fill=(255, 235, 0), width=3)
    if yr == '2026' and r['con']:
        for i, j in r['roof']: d.polygon([((x - w) / (e - w) * W, (n - y) / (n - s) * H) for x, y in sq(i, j)], outline=LAB[r['L']][1], width=3)
    im = im.crop((96, 96, 416, 416)).resize((260, 260)); b = io.BytesIO(); im.save(b, 'JPEG', quality=74)
    return 'data:image/jpeg;base64,' + base64.b64encode(b.getvalue()).decode()


def balloon(r):
    pid = r['pid']; p = r['f']['properties']; ov = CH[pid][4]; note = E(lab.get(pid, {}).get('note', '') or '')
    if r['b'] == 'A':
        sc = f"v4 bright-core <b>{scC.get(pid, 0):.2f}</b> (cut-off 0.70) · old whole-patch {scA.get(pid, 0):.2f} (cut-off 0.48)"
        sig = f"DW P(built) rise per 10 m pixel: {min(raw[pid]):.2f} – {max(raw[pid]):.2f}"
    else:
        sc = f"Branch B score <b>{r['sv']:.2f}</b> → {scB.get(pid, (0, '-'))[1]} (all Branch B patches kept)"
        sig = f"Brightness-change z per 10 m pixel: {min(raw[pid]):.1f} – {max(raw[pid]):.1f}"
    out = ''.join(f"<tr><td>{k}</td><td><b style='color:{dict((o[0], o[3]) for o in OUTC)[v]}'>{v}</b></td></tr>" for k, v in
                  (('v4 (A core ≥ 0.70)', r['oc'].get('v4')), ('old (A ≥ 0.48)', r['oc'].get('old'))) if v)
    imgs = ''.join(f"<td style='padding:2px;text-align:center'><img src='{thumb(pid, yr)}' width='260'/><br/><small><b>Wayback {yr}</b> ({'before' if yr == '2025' else 'after'}): {ov[yr][0]}</small></td>"
                   for yr in ('2025', '2026') if yr in ov)
    return f"""<![CDATA[<div style="font-family:Helvetica,Arial;font-size:12px;width:560px">
<div style="font-size:16px;font-weight:bold">{pid} · {E(VNAME)}</div>
<div style="color:#555">{E(TALUK)} taluk · {E(DIST)} · Branch {r['b']} – {'open land (Dynamic World)' if r['b'] == 'A' else 'infill among houses (Sentinel-2 brightness)'}</div><hr/>
<table cellpadding="2" style="font-size:12px">
<tr><td>Model score</td><td>{sc} → tier <b>{r['tier']}</b></td></tr>
<tr><td>Imagery label</td><td><b style="color:{LAB[r['L']][1]}">{r['L']} – {LAB[r['L']][0]}</b>{(' · ' + note) if note else ''}</td></tr>
<tr><td>Area</td><td>{float(p['area_m2']):,.0f} m² · {len(r['cells'])} grid squares of 300 m² ({len(r['cells']) * 300:,} m²)</td></tr>
<tr><td>Signal</td><td>{sig}</td></tr>
{f"<tr><td>New built-up squares</td><td>{len(r['roof'])} × 300 m² on the roof / cleared spot</td></tr>" if r['con'] else ''}
<tr><td>Location</td><td>{r['lat']:.6f}, {r['lon']:.6f}</td></tr></table>
{'<div style="margin-top:6px"><b>Validation</b><table cellpadding="2" style="font-size:12px">' + out + '</table></div>' if out else ''}
<table style="margin-top:6px"><tr>{imgs}</tr></table>
<div style="color:#777;margin-top:4px">Yellow = patch on the 300 m² grid. Red / orange squares on 2026 = new building / cleared spot. Label: visual check on Esri Wayback 2025 vs 2026.</div></div>]]>"""


# icons + legend
for code, _, _, c in OUTC:
    im = Image.new('RGBA', (96, 96), (0, 0, 0, 0)); d = ImageDraw.Draw(im); d.ellipse((4, 4, 92, 92), fill=c, outline='white', width=6)
    tw = d.textlength(code, font=F(34, 1)); d.text(((96 - tw) / 2, 28), code, font=F(34, 1), fill='white'); put(f'icons/{code}.png', im)
Lg = Image.new('RGBA', (560, 960), (255, 255, 255, 238)); d = ImageDraw.Draw(Lg); y = 18
d.text((20, y), 'New built-up 2025 to 2026', font=F(24, 1), fill='#111'); y += 32
d.text((20, y), f'{VNAME}, {DIST} · Branch A + Branch B · 300 m² grid', font=F(15), fill='#444'); y += 34
d.line((20, y, 540, y), fill='#111', width=2); y += 12
d.text((20, y), 'PATCH ON 300 m² GRID (outline colour = score tier)', font=F(15, 1), fill='#111'); y += 28
for _, t, c in TIERS: d.rectangle((24, y, 60, y + 20), fill=c, outline='#333'); d.text((74, y), t, font=F(16), fill='#111'); y += 30
y += 6; d.text((20, y), 'NEW BUILT-UP SQUARES (300 m², on the roof)', font=F(15, 1), fill='#111'); y += 28
for k in ('NEW', 'CLR'): d.rectangle((24, y, 60, y + 20), fill=LAB[k][1], outline='#333'); d.text((74, y), f'{k} – {LAB[k][0]}', font=F(16), fill='#111'); y += 30
y += 6; d.text((20, y), 'IMAGERY LABEL (all squares of the patch)', font=F(15, 1), fill='#111'); y += 28
for k in ('RENO', 'NC', 'VEG', 'NOIMG'): d.rectangle((24, y, 60, y + 20), fill=LAB[k][1], outline='#333'); d.text((74, y), f'{k} – {LAB[k][0]}', font=F(16), fill='#111'); y += 30
y += 6; d.text((20, y), 'VALIDATION ON IMAGERY (pin tag)', font=F(15, 1), fill='#111'); y += 28
for code, nm, ds, c in OUTC:
    d.ellipse((24, y - 2, 56, y + 30), fill=c, outline='white', width=2); d.text((29, y + 5), code, font=F(13, 1), fill='white')
    d.text((74, y), nm, font=F(17, 1), fill='#111'); d.text((236, y + 2), ds, font=F(15), fill='#444'); y += 36
y += 6; d.line((20, y, 540, y), fill='#bbb', width=1); y += 12
for s in ['Grid square = 17.3 × 17.3 m = 300 m² (fixed UTM 43N grid).', 'Construction = NEW + CLR on Esri Wayback (Feb 2025 vs 2026).',
          'Branch A kept if v4 score ≥ 0.70; Branch B keeps every patch.', 'Imagery folders: Wayback 2025 / 2026, shown when zoomed in.', 'Click any patch, square or pin for details.']:
    d.text((20, y), s, font=F(15), fill='#333'); y += 22
put('legend.png', Lg.crop((0, 0, 560, y + 14)))

# summary
def m(key):
    rr = [r for r in rows if r['oc']]; c = {k: sum(1 for r in rr if r['oc'][key] == k) for k in ('TP', 'FP', 'FN', 'TN')}
    pr = c['TP'] / max(c['TP'] + c['FP'], 1); rc = c['TP'] / max(c['TP'] + c['FN'], 1); return c, pr, rc
srows = ''.join(f"<tr><td>{n}</td>" + ''.join(f"<td align=right>{m(k)[0][t]}</td>" for t in ('TP', 'FP', 'FN', 'TN')) + f"<td align=right><b>{m(k)[1]:.2f}</b></td><td align=right>{m(k)[2]:.2f}</td></tr>"
                for n, k in (('v4 (A core ≥ 0.70, B all)', 'v4'), ('old (A ≥ 0.48, B all)', 'old')))
nn = {k: [r for r in rows if r['L'] == k] for k in ('NEW', 'CLR', 'RENO')}
KM = ['<?xml version="1.0" encoding="UTF-8"?>\n<kml xmlns="http://www.opengis.net/kml/2.2" xmlns:gx="http://www.google.com/kml/ext/2.2"><Document>',
      f'<name>{E(VNAME)} ({E(DIST)}) · New built-up 2025→2026 · 300 m² grid</name><open>1</open>',
      f"""<description><![CDATA[<div style="font-family:Helvetica;font-size:12px;width:500px"><b>New built-up detection, {E(VNAME)} ({E(DIST)}), 2025 → 2026</b><br/>
{len(rows)} patches (Branch A {sum(r['b'] == 'A' for r in rows)}, Branch B {sum(r['b'] == 'B' for r in rows)}), every one checked on Esri Wayback.<br/>
New construction: <b>{len(nn['NEW'])} NEW + {len(nn['CLR'])} CLR</b> · repaint (RENO): {len(nn['RENO'])}<br/><br/>
<table cellpadding=2 style="font-size:11px"><tr><th align=left>Setting</th><th>TP</th><th>FP</th><th>FN</th><th>TN</th><th>Precision</th><th>Recall</th></tr>{srows}</table>
<br/>Construction = NEW + CLR. Recall is within the detected patches.</div>]]></description>"""]
for code, *_ in OUTC:
    KM.append(f'<Style id="o{code}"><IconStyle><scale>0.9</scale><Icon><href>icons/{code}.png</href></Icon><hotSpot x="0.5" y="0.5" xunits="fraction" yunits="fraction"/></IconStyle>'
              f'<LabelStyle><color>ffffffff</color><scale>0.75</scale></LabelStyle><BalloonStyle><text>$[description]</text></BalloonStyle></Style>')
for code, _, c in TIERS:
    KM.append(f'<Style id="t{code}"><LineStyle><color>{kcol(c, 255)}</color><width>2.4</width></LineStyle><PolyStyle><color>{kcol(c, 70)}</color></PolyStyle>'
              f'<BalloonStyle><text>$[description]</text></BalloonStyle></Style>')
for k in LAB:
    KM.append(f'<Style id="l{k}"><LineStyle><color>{kcol(LAB[k][1], 255)}</color><width>1.6</width></LineStyle><PolyStyle><color>{kcol(LAB[k][1], 120)}</color></PolyStyle>'
              f'<BalloonStyle><text>$[description]</text></BalloonStyle></Style>')
for k in ('NEW', 'CLR'):
    KM.append(f'<Style id="c{k}"><LineStyle><color>ffffffff</color><width>1.2</width></LineStyle><PolyStyle><color>{kcol(LAB[k][1], 200)}</color></PolyStyle>'
              f'<BalloonStyle><text>$[description]</text></BalloonStyle></Style>')
KM.append('<Style id="vb"><LineStyle><color>ff00ffff</color><width>2.5</width></LineStyle><PolyStyle><fill>0</fill></PolyStyle></Style>'
          '<Style id="radio"><ListStyle><listItemType>radioFolder</listItemType></ListStyle></Style>'
          '<ScreenOverlay><name>Legend</name><Icon><href>legend.png</href></Icon><overlayXY x="0" y="0" xunits="fraction" yunits="fraction"/>'
          '<screenXY x="0.01" y="0.04" xunits="fraction" yunits="fraction"/><size x="0" y="0" xunits="pixels" yunits="pixels"/></ScreenOverlay>')
KM.append(f'<Placemark><name>{E(VNAME)} village boundary</name><styleUrl>#vb</styleUrl><MultiGeometry>{"".join(poly(r) for r in rings(VF["geometry"]))}</MultiGeometry></Placemark>')
BAL = {r['pid']: balloon(r) for r in rows}
# 2. new built-up squares
KM.append(f'<Folder><name>New built-up squares · {len(nn["NEW"]) + len(nn["CLR"])} sites</name><open>1</open>')
for k in ('NEW', 'CLR'):
    KM.append(f'<Folder><name>{k} – {LAB[k][0]} ({len(nn[k])})</name>')
    for r in sorted(nn[k], key=lambda r: -len(r['roof'])):
        KM.append(f'<Placemark><name>{r["pid"]}</name><styleUrl>#c{k}</styleUrl><description>{BAL[r["pid"]]}</description><MultiGeometry>{"".join(poly(sq(i, j)) for i, j in r["roof"])}</MultiGeometry></Placemark>')
    KM.append('</Folder>')
KM.append('</Folder>')
# 2b. every patch by imagery label, all its 300 m2 squares filled with the label colour
KM.append(f'<Folder><name>Patches by imagery label ({len(rows)}) · 300 m² squares</name><open>1</open>')
for k in LAB:
    x = [r for r in rows if r['L'] == k]
    if not x: continue
    KM.append(f'<Folder><name>{k} – {LAB[k][0]} ({len(x)})</name><visibility>{0 if k in ("NEW", "CLR") else 1}</visibility>')
    for r in sorted(x, key=lambda r: -len(r['cells'])):
        KM.append(f'<Placemark><name>{r["pid"]} · {k}</name><visibility>{0 if k in ("NEW", "CLR") else 1}</visibility><styleUrl>#l{k}</styleUrl><description>{BAL[r["pid"]]}</description>'
                  f'<MultiGeometry>{"".join(poly(sq(i, j)) for i, j in r["cells"])}</MultiGeometry></Placemark>')
    KM.append('</Folder>')
KM.append('</Folder>')
# 3. patches on grid by tier
KM.append(f'<Folder><name>Patches on 300 m² grid by score tier ({len(rows)})</name><open>1</open>')
for code, nm, _ in TIERS:
    x = [r for r in rows if r['tier'] == code]; KM.append(f'<Folder><name>{E(nm)} · {len(x)}</name>')
    for r in sorted(x, key=lambda r: -r['sv']):
        KM.append(f'<Placemark><name>{r["pid"]} · {r["L"]} · {r["sv"]:.2f}</name><styleUrl>#t{code}</styleUrl><description>{BAL[r["pid"]]}</description>'
                  f'<MultiGeometry>{"".join(poly(g) for g in outline(r["cells"]))}</MultiGeometry></Placemark>')
    KM.append('</Folder>')
KM.append('</Folder>')
# 4. validation pins
J = [r for r in rows if r['oc']]
KM.append(f'<Folder><name>Validation tags · {len(J)} checked patches</name><open>1</open><styleUrl>#radio</styleUrl>')
for key, nm in (('v4', 'v4: A core ≥ 0.70, B all'), ('old', 'old: A ≥ 0.48, B all')):
    on = 1 if key == 'v4' else 0
    KM.append(f'<Folder><name>{nm}</name><visibility>{on}</visibility>')
    for code, cn, *_ in OUTC:
        x = [r for r in J if r['oc'][key] == code]; KM.append(f'<Folder><name>{code} · {cn} ({len(x)})</name><visibility>{on}</visibility>')
        for r in x:
            KM.append(f'<Placemark><name>{code} {r["L"]}</name><visibility>{on}</visibility><styleUrl>#o{code}</styleUrl><description>{BAL[r["pid"]]}</description>'
                      f'<Point><coordinates>{r["lon"]:.6f},{r["lat"]:.6f},0</coordinates></Point></Placemark>')
        KM.append('</Folder>')
    KM.append('</Folder>')
KM.append('</Folder>')
# 5. imagery
KM.append('<Folder><name>Esri Wayback imagery (every patch)</name><styleUrl>#radio</styleUrl>')
for yr, nm in (('2025', 'Wayback 2025 · before (Jan–Apr 2025)'), ('2026', 'Wayback 2026 · after (Dec 2025–Apr 2026)')):
    on = 1 if yr == '2026' else 0; KM.append(f'<Folder><name>{nm}</name><visibility>{on}</visibility>')
    for r in rows:
        n, s, e, w, ov = CH[r['pid']]
        if yr not in ov: continue
        KM.append(f'<GroundOverlay><name>{r["pid"]} · {ov[yr][0]}</name><visibility>{on}</visibility><drawOrder>{1 if yr == "2025" else 2}</drawOrder>'
                  f'<Icon><href>img/{r["pid"]}_{yr}.jpg</href></Icon><Region><LatLonAltBox><north>{n}</north><south>{s}</south><east>{e}</east><west>{w}</west></LatLonAltBox>'
                  f'<Lod><minLodPixels>96</minLodPixels></Lod></Region><LatLonBox><north>{n}</north><south>{s}</south><east>{e}</east><west>{w}</west></LatLonBox></GroundOverlay>')
    KM.append('</Folder>')
KM.append('</Folder></Document></kml>')
fn = f"{OUTD}/{DIST}_{VNAME.replace(' ', '_').replace('(', '').replace(')', '')}.kmz"
with zipfile.ZipFile(fn, 'w', zipfile.ZIP_DEFLATED) as z:
    z.writestr('doc.kml', '\n'.join(KM))
    for n_, b_ in files.items(): z.writestr(n_, b_, compress_type=zipfile.ZIP_STORED)
print(fn, f'{os.path.getsize(fn) / 1e6:.1f} MB', 'patches', len(rows), 'NEW', len(nn['NEW']), 'CLR', len(nn['CLR']), 'v4', m('v4')[0], f"P {m('v4')[1]:.2f} R {m('v4')[2]:.2f}")
