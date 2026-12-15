"""Add one plain_model run (Branch A + Branch B) to the web portal.

usage: python3.14 build_portal.py <OUT_DIR> <District> [cutoff=0.48]
Reads  OUT_DIR/{dw_patches,infill_patches}.geojson, scores_A.csv, pixels_A.csv, pixels_B.csv, labels.csv
Writes /Users/karan/Desktop/Kerala/portal/site/img/<NAME>_25.jpg, <NAME>_26.jpg  (clean Wayback chips)
       /Users/karan/Desktop/Kerala/portal/site/data.json  (merged: replaces earlier records of the same villages)
NAME = 3 letters of village + branch + patch no, e.g. MUR-A-012, MUR-B-003.
Outline and 10 m pixel squares are stored in image pixel coords and drawn by the page (coloured by label)."""
import sys, os, csv, json, math
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
sys.path.insert(0, '/Users/karan/Desktop/Kerala/combined_pipeline/tools')
import wb, wayback_pick as K

O, DIST = sys.argv[1], sys.argv[2]
CUT = float(sys.argv[3]) if len(sys.argv) > 3 else 0.48
SITE = '/Users/karan/Desktop/Kerala/portal/site'; IMG = f'{SITE}/img'; os.makedirs(IMG, exist_ok=True)
P = 360
CONS = {'NEW', 'CLR'}

GA = json.load(open(f'{O}/dw_patches.geojson'))['features']
GB = json.load(open(f'{O}/infill_patches.geojson'))['features']
SC = {r['id']: float(r['score']) for r in csv.DictReader(open(f'{O}/scores_A.csv'))}
if os.environ.get('ASCORE') == 'core':   # approach v4: Branch A scored on brightest 20% pixels
    SC = {r['id']: float(r['score_core']) for r in csv.DictReader(open(f'{O}/scores_A_core.csv'))}
SB = {r['id']: r for r in csv.DictReader(open(f'{O}/scores_B.csv'))} if os.path.exists(f'{O}/scores_B.csv') else {}
TER = {int(r['village_code']): r['district'] for r in csv.DictReader(open('/Users/karan/Desktop/Kerala/pan_kerala/kerala_villages_terrain.csv'))}
dist = lambda c: TER.get(int(c), DIST) if DIST == 'auto' else DIST
LB = {r['id']: r['label'] for r in csv.DictReader(open(f'{O}/labels.csv'))} if os.path.exists(f'{O}/labels.csv') else {}
PX = {}
for br in 'AB':
    for r in csv.DictReader(open(f'{O}/pixels_{br}.csv')):
        PX.setdefault(r['id'], []).append((float(r['lon']), float(r['lat']), float(r['value'])))

# 3-letter village codes, unique across the whole portal
old = json.load(open(f'{SITE}/data.json')) if os.path.exists(f'{SITE}/data.json') else {'villages': [], 'patches': []}
used = {v['abbr']: v['code'] for v in old['villages']}
def abbr(name, code):
    w = ''.join(c for c in name.upper() if c.isalpha())
    for a in [w[:3]] + [w[0] + w[i] + w[j] for i in range(1, len(w)) for j in range(i + 1, len(w))]:
        if used.get(a) in (None, code): used[a] = code; return a
    return str(code)

def tier(s): return 'TOP' if s >= 0.65 else 'HIGH' if s >= 0.50 else 'KEEP' if s >= 0.40 else 'DROP'

def one(f, br):
    pr = f['properties']; pid = pr['id']; code = int(pr['village_code'])
    name = f"{AB[code]}-{br}-{pid.split('-')[-1]}"
    lon, lat = K.cen(f['geometry']); area = float(pr['area_m2'])
    z = 18 if area < 6000 else (17 if area < 25000 else 16)
    s25 = K.choose(lon, lat, '2025-02-15', '2024-12-01', '2025-04-30', K.C25)
    s26 = K.choose(lon, lat, '2026-02-15', '2025-12-01', '2026-04-30', K.C26)
    dot = {'type': 'Polygon', 'coordinates': [[[lon, lat], [lon, lat]]]}
    for (rel, fb), yy in ((s25, '25'), (s26, '26')):
        fn = f'{IMG}/{name}_{yy}.jpg'
        if os.path.exists(fn): continue
        try: im = wb.chip(rel[1], lon, lat, dot, z, size=P) if rel else Image.new('RGB', (P, P), (225, 225, 225))
        except Exception: im = Image.new('RGB', (P, P), (225, 225, 225))
        im.save(fn, quality=80)
    cx, cy = wb.txy(lon, lat, z); x0, y0 = int(cx - P / 2), int(cy - P / 2)
    xy = lambda a, b: [round(wb.txy(a, b, z)[0] - x0, 1), round(wb.txy(a, b, z)[1] - y0, 1)]
    polys = f['geometry']['coordinates'] if f['geometry']['type'] == 'MultiPolygon' else [f['geometry']['coordinates']]
    mpp = 156543.03392 * math.cos(math.radians(lat)) / 2 ** z
    lab = LB.get(pid, 'TODO'); pos = lab in CONS
    r = dict(name=name, id=pid, district=dist(code), village=pr['village'], code=code, br=br, area=int(area),
             lon=round(lon, 6), lat=round(lat, 6), z=z, sq=round(10 / mpp, 2), label=lab,
             wb25=s25[0][0] if s25[0] else '', wb25_out=bool(s25[1]), wb26=s26[0][0] if s26[0] else '', wb26_out=bool(s26[1]),
             outline=[[xy(a, b) for a, b in poly[0]] for poly in polys],
             px=[xy(a, b) + [round(v, 3)] for a, b, v in PX.get(pid, [])])
    if br == 'A':
        s = SC.get(pid, float('nan')); kept = s >= CUT
        r.update(score=round(s, 3), tier=tier(s), kept=kept,
                 dw=dict(base=pr['base_before'], after=pr['now_after'], rise=pr['rise'], feb=pr['feb_rise'],
                         t0=pr['trees_before'], t1=pr['trees_after']))
    else:
        kept = True
        if pid in SB and SB[pid]['btier'] != 'NA': r.update(bscore=float(SB[pid]['bscore']), btier=SB[pid]['btier'])
        r.update(score=None, tier='B', kept=True,
                 inf=dict(z=pr['z_bright'], db=pr['d_bright'], dn=pr['d_ndvi'], dvh=pr['d_vh'],
                          b0=pr['bright_before'], b1=pr['bright_after'], p0=pr['dw_built_before'], p1=pr['dw_built_after']))
    r['tag'] = '' if lab in ('TODO', 'NOIMG', 'UNSURE') else ('TP' if kept and pos else 'FP' if kept else 'FN' if pos else 'TN')
    return r

codes = sorted({int(f['properties']['village_code']) for f in GA + GB})
vname = {int(f['properties']['village_code']): f['properties']['village'] for f in GA + GB}
AB = {c: abbr(vname[c], c) for c in codes}
todo = [(f, 'A') for f in GA] + [(f, 'B') for f in GB]
with ThreadPoolExecutor(10) as ex: recs = list(ex.map(lambda t: one(*t), todo))

V = [v for v in old['villages'] if v['code'] not in AB]
for c in codes:
    V.append(dict(code=c, name=vname[c], abbr=AB[c], district=dist(c), cutoff=CUT, run=os.path.basename(O.rstrip('/'))))
P_ = [p for p in old['patches'] if p['code'] not in AB] + recs
V.sort(key=lambda v: (v['district'], v['name'])); P_.sort(key=lambda p: (p['district'], p['village'], p['br'], p['name']))
json.dump(dict(villages=V, patches=P_), open(f'{SITE}/data.json', 'w'), separators=(',', ':'))
print('portal records', len(recs), 'villages', len(codes), 'total patches', len(P_), 'labelled', sum(r['label'] != 'TODO' for r in recs))
