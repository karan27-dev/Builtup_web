"""Google Earth KMZ for all plain units of Ernakulam: DW + L1 patches, score tiers, validation outcome (TP/FP/FN/TN)
at four cut-offs, and georeferenced Esri Wayback 2025 / 2026 overlays cut from the review cards (zoom 18, 330 px, centred on the patch).
Run with the GIS venv. Output: PDF_Reports/7_DW_Pilot/terrain/Ernakulam_Plain_NewBuiltup_2025_2026.kmz"""
import os, io, csv, json, math, zipfile, html, base64
import numpy as np, pandas as pd
from PIL import Image, ImageDraw, ImageFont
ROOT = '/Users/karan/Desktop/Kerala'; P = f'{ROOT}/district_run/ernakulam/dw_pilot'
OUTD = f'{ROOT}/district_run/ernakulam/PDF_Reports/7_DW_Pilot/terrain'; OUT = f'{OUTD}/Ernakulam_Plain_NewBuiltup_2025_2026.kmz'
D = pd.read_csv(f'{OUTD}/Ernakulam_Plain_patches.csv')
ONLY = os.environ.get('ONLY_SET')
if ONLY: D = D[D.set == ONLY].copy(); OUT = os.environ.get('KMZ_OUT', OUT)
VIL = os.environ.get('ONLY_VILLAGE')
if VIL: D = D[D.village == VIL].copy()
VIL = os.environ.get('ONLY_VILLAGE')
if VIL: D = D[D.village == VIL].copy()
SRC = {'Pilot (6 villages)': (f'{P}/final/patches_all.geojson', f'{P}/human_check'), 'Test A (5 villages)': (f'{P}/batch2/patches.geojson', f'{P}/batch2'),
       'Group G1': (f'{P}/groups/G1/patches.geojson', f'{P}/groups/G1')}
for g in ('P1', 'P2', 'P3', 'P4'): SRC[f'Town group {g}'] = (f'{P}/plain_groups/{g}/patches.geojson', f'{P}/plain_groups/{g}')
for g in ('T1', 'T2', 'T3', 'T4'): SRC[f'Group {g}'] = (f'{P}/remaining/{g}/patches.geojson', f'{P}/remaining/{g}')
GEOM, SHEET, CARD = {}, {}, {}
for st, (gj, cd) in SRC.items():
    for f in json.load(open(gj))['features']: GEOM[f['properties']['id']] = (f['geometry'], f['properties'])
    if os.path.exists(f'{cd}/human_check_sheet.csv'):
        for r in csv.DictReader(open(f'{cd}/human_check_sheet.csv')): SHEET[r['id']] = r; CARD[r['id']] = f'{cd}/cards/{r["id"]}.jpg'
LABEL_TXT = {'NEW': 'New building / roof', 'CLR': 'Cleared plot / construction site', 'NC': 'No change', 'VEG': 'Trees cut / crop change', 'UNSURE': 'Unsure'}
TIERS = [('TOP', 'Top  (p ≥ 0.65)', '#b2182b'), ('HIGH', 'High (0.50–0.65)', '#ef8a62'), ('KEEP', 'Keep (0.40–0.50)', '#fddb6d'), ('DROP', 'Drop (p < 0.40)', '#9e9e9e')]
OUTC = [('TP', 'True positive', 'kept · construction', '#1a9850'), ('FP', 'False positive', 'kept · not construction', '#c51b7d'),
        ('FN', 'False negative', 'dropped · construction', '#2166ac'), ('TN', 'True negative', 'dropped · not construction', '#7f7f7f')]
CUTS = [0.40, 0.50, 0.65, 0.80]; DEFAULT = 0.50
def kcol(hexc, a):  # KML aabbggrr
    h = hexc.lstrip('#'); return f'{a:02x}{h[4:6]}{h[2:4]}{h[0:2]}'
def outcome(score, t, c): return ('TP' if t else 'FP') if score >= c else ('FN' if t else 'TN')
FONT = '/System/Library/Fonts/HelveticaNeue.ttc'
F = lambda s, b=0: ImageFont.truetype(FONT, s, index=1 if b else 0)
files = {}
def put(name, im, q=80):
    b = io.BytesIO(); im.save(b, 'PNG' if name.endswith('.png') else 'JPEG', quality=q, optimize=True); files[name] = b.getvalue()
# icons
for code, _, _, c in OUTC:
    im = Image.new('RGBA', (96, 96), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.ellipse((4, 4, 92, 92), fill=c, outline='white', width=6)
    tw = d.textlength(code, font=F(34, 1)); d.text(((96 - tw) / 2, 28), code, font=F(34, 1), fill='white'); put(f'icons/{code}.png', im)
# legend
L = Image.new('RGBA', (520, 640), (255, 255, 255, 238)); d = ImageDraw.Draw(L); y = 18
d.text((20, y), 'New built-up 2025 to 2026', font=F(24, 1), fill='#111'); y += 32
d.text((20, y), ((os.environ['ONLY_VILLAGE'] + ', Ernakulam (pilot)') if os.environ.get('ONLY_VILLAGE') else 'Ernakulam · pilot, 6 plain villages' if os.environ.get('ONLY_SET') else 'Ernakulam · plain units') + ' · DW rule + L1 filter', font=F(15), fill='#444'); y += 34
d.line((20, y, 500, y), fill='#111', width=2); y += 12
d.text((20, y), 'PATCH SCORE TIER (polygon colour)', font=F(15, 1), fill='#111'); y += 28
for _, t, c in TIERS:
    d.rectangle((24, y, 60, y + 20), fill=c, outline='#333'); d.text((74, y), t, font=F(17), fill='#111'); y += 30
y += 8; d.text((20, y), 'VALIDATION ON IMAGERY (pin tag)', font=F(15, 1), fill='#111'); y += 28
for code, nm, ds, c in OUTC:
    d.ellipse((24, y - 2, 56, y + 30), fill=c, outline='white', width=2); d.text((29, y + 5), code, font=F(13, 1), fill='white')
    d.text((74, y), nm, font=F(17, 1), fill='#111'); d.text((236, y + 2), ds, font=F(15), fill='#444'); y += 36
y += 6; d.line((20, y, 500, y), fill='#bbb', width=1); y += 12
for s in ['Kept = score ≥ chosen cut-off (folder: 0.40 / 0.50 / 0.65 / 0.80).',
          'Construction = new building or cleared building plot on',
          'Esri Wayback (Feb 2025 vs latest) and Sentinel-2.',
          'Imagery folders: Wayback 2025 (before) / 2026 (after),',
          'shown when zoomed in. Click any pin for details.']:
    d.text((20, y), s, font=F(15), fill='#333'); y += 22
L = L.crop((0, 0, 520, y + 14)); put('legend.png', L)
# per-patch imagery crops, georeferenced (cards: two 330 px Wayback chips at z18 centred on lon/lat)
def px2ll(px, py, z=18):
    n = 256 * 2 ** z; return px / n * 360 - 180, math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * py / n))))
def txy(lon, lat, z=18):
    n = 2 ** z; return ((lon + 180) / 360 * n * 256, (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n * 256)
OVR = {}; THUMB = {}
J = D[D.judged == True]
for pid in J.id:
    if pid not in CARD or not os.path.exists(CARD[pid]): continue
    s = SHEET[pid]; lon, lat = float(s['lon']), float(s['lat']); cx, cy = txy(lon, lat); x0, y0 = int(cx - 165), int(cy - 165)
    w, n_ = px2ll(x0, y0); e, s_ = px2ll(x0 + 330, y0 + 330)
    card = Image.open(CARD[pid]).convert('RGB'); ov = {}
    for k, (yr, key) in enumerate((('2025', 'wayback_2025'), ('2026', 'wayback_2026'))):
        if not s.get(key): continue
        cr = card.crop((12 + k * 342, 62, 342 + k * 342, 392)); put(f'img/{pid}_{yr}.jpg', cr, 78); ov[yr] = s[key]
        tb = io.BytesIO(); cr.resize((250, 250)).save(tb, 'JPEG', quality=72); THUMB[(pid, yr)] = 'data:image/jpeg;base64,' + base64.b64encode(tb.getvalue()).decode()
    OVR[pid] = (n_, s_, e, w, ov)
# KML
def coords(ring): return ' '.join(f'{x:.6f},{y:.6f},0' for x, y in ring)
def poly_kml(g):
    ps = g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]
    out = ''.join('<Polygon><tessellate>1</tessellate><outerBoundaryIs><LinearRing><coordinates>' + coords(p[0]) + '</coordinates></LinearRing></outerBoundaryIs>'
                  + ''.join('<innerBoundaryIs><LinearRing><coordinates>' + coords(h) + '</coordinates></LinearRing></innerBoundaryIs>' for h in p[1:]) + '</Polygon>' for p in ps)
    return f'<MultiGeometry>{out}</MultiGeometry>' if len(ps) > 1 else out
def tier(sc): return 'TOP' if sc >= 0.65 else 'HIGH' if sc >= 0.50 else 'KEEP' if sc >= 0.40 else 'DROP'
def balloon(r):
    pid = r.id; g, pr = GEOM.get(pid, (None, {})); s = SHEET.get(pid, {}); lab = r.label if isinstance(r.label, str) else ''
    con = 'Construction' if r.t == True else ('Not construction' if r.judged else 'Not checked')
    rows = ''.join(f"<tr><td>p ≥ {c:.2f}</td><td><b style='color:{dict((o[0], o[3]) for o in OUTC)[outcome(r.score, r.t == True, c)]}'>{outcome(r.score, r.t == True, c)}</b></td></tr>" for c in CUTS) if r.judged else ''
    imgs = ''
    if pid in OVR:
        ov = OVR[pid][4]
        imgs = '<table><tr>' + ''.join(f"<td style='padding:2px'><img src='{THUMB.get((pid, yr), '')}' width='250'/><br/><small>Wayback {yr} (before): {ov[yr]}</small></td>" if yr == '2025' else f"<td style='padding:2px'><img src='{THUMB.get((pid, yr), '')}' width='250'/><br/><small>Wayback {yr} (after): {ov[yr]}</small></td>" for yr in ('2025', '2026') if yr in ov) + '</tr></table>'
    area = pr.get('area_m2') or s.get('area_m2') or ''
    return f"""<![CDATA[<div style="font-family:Helvetica,Arial;font-size:12px;width:540px">
<div style="font-size:16px;font-weight:bold">{pid} · {html.escape(str(r.village))}</div>
<div style="color:#555">{html.escape(str(r.taluk))} taluk · {html.escape(str(r.set))}</div><hr/>
<table style="font-size:12px" cellpadding="2">
<tr><td>Model score p</td><td><b>{r.score:.2f}</b> → tier <b>{tier(r.score)}</b></td></tr>
<tr><td>Area</td><td>{float(area):,.0f} m² ({float(area)/4047:.2f} acre)</td></tr>
<tr><td>DW P(built) Jan–Mar</td><td>2025 {s.get('dw_base_2025','–')} → 2026 {s.get('dw_now_2026','–')} (Feb–Feb {s.get('dw_feb_rise','–')})</td></tr>
<tr><td>Imagery label</td><td><b>{LABEL_TXT.get(lab, 'Not checked')}</b> ({con})</td></tr></table>
{'<div style="margin-top:6px"><b>Outcome by cut-off</b><table cellpadding="2" style="font-size:12px">' + rows + '</table></div>' if rows else ''}
{imgs}
<div style="color:#777;margin-top:4px">Yellow line = patch boundary. Labels: visual check on Esri Wayback 2025 vs 2026 (AI-assisted, re-checked 8 Dec 2026).</div></div>]]>"""
def cen(g):
    ps = g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]
    pts = [p for poly in ps for p in poly[0]]; return sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
K = ['<?xml version="1.0" encoding="UTF-8"?>\n<kml xmlns="http://www.opengis.net/kml/2.2" xmlns:gx="http://www.google.com/kml/ext/2.2"><Document>',
     f'<name>{VIL + " (Ernakulam pilot)" if VIL else "Ernakulam pilot (6 villages)" if ONLY else "Ernakulam plain units"} · New built-up 2025→2026</name><open>1</open>']
# summary description
def m(c):
    j = D[D.judged == True]; w = j.w.values; t = j.t.astype(bool).values; p = (j.score >= c).values if c is not None else np.ones(len(j), bool)
    tp, fp, fn, tn = [(w * v).sum() for v in (p & t, p & ~t, ~p & t, ~p & ~t)]; return tp, fp, fn, tn, tp / (tp + fp), tp / (tp + fn)
srows = ''.join(f'<tr><td>{n}</td>' + ''.join(f'<td align=right>{v:,.0f}</td>' for v in m(c)[:4]) + f'<td align=right><b>{m(c)[4]:.2f}</b></td><td align=right>{m(c)[5]:.2f}</td></tr>'
                for n, c in (('Rule only', None), ('p ≥ 0.40', .40), ('p ≥ 0.50', .50), ('p ≥ 0.65', .65), ('p ≥ 0.80', .80)))
K.append(f"""<description><![CDATA[<div style="font-family:Helvetica;font-size:12px;width:480px"><b>New built-up detection, plain units of Ernakulam (2025 → 2026)</b><br/>
{(VIL + ' village, pilot set (all patches checked)') if VIL else 'Pilot: Karukutty, Parakkadavu, Mookkannoor, Kizhakkambalam, Kunnukara, Edavanakkad (all patches checked)' if ONLY else '59 plain census units (13 villages, 46 towns); 56 gave candidates'} · {len(D):,} Dynamic World patches · {int(D.judged.sum())} checked on imagery.<br/><br/>
<table border=0 cellpadding=2 style="font-size:11px"><tr><th align=left>Method</th><th>TP</th><th>FP</th><th>FN</th><th>TN</th><th>Precision</th><th>Recall</th></tr>{srows}</table>
<br/>Counts weighted to all patches (sampled groups). Recall is within Dynamic World candidates.</div>]]></description>""")
# styles
for code, nm, ds, c in OUTC:
    K.append(f'<Style id="o{code}"><IconStyle><scale>0.9</scale><Icon><href>icons/{code}.png</href></Icon><hotSpot x="0.5" y="0.5" xunits="fraction" yunits="fraction"/></IconStyle>'
             f'<LabelStyle><color>ffffffff</color><scale>0.75</scale></LabelStyle><BalloonStyle><text>$[description]</text></BalloonStyle></Style>')
for code, nm, c in TIERS:
    K.append(f'<Style id="t{code}"><LineStyle><color>{kcol(c, 255)}</color><width>2.2</width></LineStyle><PolyStyle><color>{kcol(c, 110)}</color></PolyStyle>'
             f'<LabelStyle><scale>0</scale></LabelStyle><BalloonStyle><text>$[description]</text></BalloonStyle></Style>')
K.append('<Style id="vb"><LineStyle><color>ffffffff</color><width>1.6</width></LineStyle><PolyStyle><fill>0</fill></PolyStyle><IconStyle><scale>0</scale></IconStyle>'
         '<LabelStyle><color>ffe0e0e0</color><scale>0.9</scale></LabelStyle></Style>')
K.append('<Style id="radio"><ListStyle><listItemType>radioFolder</listItemType></ListStyle></Style>')
K.append('<ScreenOverlay><name>Legend</name><Icon><href>legend.png</href></Icon><overlayXY x="0" y="0" xunits="fraction" yunits="fraction"/>'
         '<screenXY x="0.01" y="0.04" xunits="fraction" yunits="fraction"/><size x="0" y="0" xunits="pixels" yunits="pixels"/></ScreenOverlay>')
# boundaries
T = {r['VILLAGE_CODE']: r for r in csv.DictReader(open(f'{ROOT}/district_run/ernakulam/village_terrain.csv'))}
gj = json.load(open(f'{ROOT}/kerala_villages.geojson')); seen = {}
for f in gj['features']:
    p = f['properties']; c = p['VILLAGE_CODE']
    if p['DISTRICT_NAME'] == 'Ernakulam' and T.get(c, {}).get('terrain') == 'plain' and (not ONLY or (p['VILLAGE_NAME'] or '').split(' (')[0] in set(D.village)): seen.setdefault(c, []).append(f)
K.append(f'<Folder><name>{"Village boundaries" if ONLY else "Plain unit boundaries"} ({len(seen)})</name>')
for c, fs in sorted(seen.items(), key=lambda kv: kv[1][0]['properties']['VILLAGE_NAME'] or 'zz'):
    p = fs[0]['properties']; nm = p['VILLAGE_NAME'] or f"{p['SUB_DISTRICT_NAME']} town {c}"; npch = int((D.village.astype(str).str.startswith(nm.split(' (')[0]) | D.village.astype(str).str.endswith(c)).sum())
    lon, lat = cen(fs[0]['geometry'])
    K.append(f'<Placemark><name>{html.escape(nm)}</name><styleUrl>#vb</styleUrl><description>{html.escape(p["SUB_DISTRICT_NAME"])} taluk · {float(p["AREA_KM2"]):.1f} km² · {npch} DW patches</description>'
             f'<MultiGeometry><Point><coordinates>{lon:.6f},{lat:.6f},0</coordinates></Point>' + ''.join(poly_kml(f['geometry']) for f in fs) + '</MultiGeometry></Placemark>')
K.append('</Folder>')
# patches by tier
K.append(f'<Folder><name>Patches by score tier ({len(D):,})</name><open>1</open>')
D['tier'] = D.score.map(tier)
for code, nm, c in TIERS:
    x = D[D.tier == code]; K.append(f'<Folder><name>{html.escape(nm)} · {len(x)}</name>')
    for r in x.itertuples():
        if r.id not in GEOM: continue
        K.append(f'<Placemark><name>{r.id} · p {r.score:.2f}</name><styleUrl>#t{code}</styleUrl><description>{balloon(r)}</description>{poly_kml(GEOM[r.id][0])}</Placemark>')
    K.append('</Folder>')
K.append('</Folder>')
# validation
J = D[D.judged == True]
K.append(f'<Folder><name>Validation tags · {len(J)} checked patches</name><open>1</open><styleUrl>#radio</styleUrl>')
for c in CUTS:
    K.append(f'<Folder><name>Cut-off p ≥ {c:.2f}</name><visibility>{1 if c == DEFAULT else 0}</visibility>{"<open>1</open>" if c == DEFAULT else ""}')
    oc = J.apply(lambda r: outcome(r.score, r.t == True, c), axis=1)
    for code, nm, ds, col in OUTC:
        x = J[oc == code]; K.append(f'<Folder><name>{code} · {nm} ({len(x)})</name><visibility>{1 if c == DEFAULT else 0}</visibility>')
        for r in x.itertuples():
            if r.id not in GEOM: continue
            lon, lat = cen(GEOM[r.id][0])
            K.append(f'<Placemark><name>{code} {r.score:.2f}</name><visibility>{1 if c == DEFAULT else 0}</visibility><styleUrl>#o{code}</styleUrl><description>{balloon(r)}</description>'
                     f'<Point><coordinates>{lon:.6f},{lat:.6f},0</coordinates></Point></Placemark>')
        K.append('</Folder>')
    K.append('</Folder>')
K.append('</Folder>')
# imagery
K.append('<Folder><name>Esri Wayback imagery (checked patches)</name><styleUrl>#radio</styleUrl>')
for yr, nm in (('2025', 'Wayback 2025 · before (Jan–Mar 2025)'), ('2026', 'Wayback 2026 · after (latest)')):
    K.append(f'<Folder><name>{nm}</name><visibility>{1 if yr == "2026" else 0}</visibility>')
    for pid, (n_, s_, e, w, ov) in OVR.items():
        if yr not in ov: continue
        K.append(f'<GroundOverlay><name>{pid} · {ov[yr]}</name><visibility>{1 if yr == "2026" else 0}</visibility><drawOrder>{1 if yr == "2025" else 2}</drawOrder>'
                 f'<Icon><href>img/{pid}_{yr}.jpg</href></Icon><Region><LatLonAltBox><north>{n_}</north><south>{s_}</south><east>{e}</east><west>{w}</west></LatLonAltBox>'
                 f'<Lod><minLodPixels>96</minLodPixels></Lod></Region><LatLonBox><north>{n_}</north><south>{s_}</south><east>{e}</east><west>{w}</west></LatLonBox></GroundOverlay>')
    K.append('</Folder>')
K.append('</Folder></Document></kml>')
with zipfile.ZipFile(OUT, 'w', zipfile.ZIP_DEFLATED) as z:
    z.writestr('doc.kml', '\n'.join(K))
    for n, b in files.items(): z.writestr(n, b, compress_type=zipfile.ZIP_STORED)
print('patches', len(D), 'geom', sum(i in GEOM for i in D.id), 'checked', len(J), 'overlays', len(OVR), 'MB', round(os.path.getsize(OUT) / 1e6, 1))
