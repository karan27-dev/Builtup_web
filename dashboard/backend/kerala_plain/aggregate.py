"""Kerala plain units -> two classes (NEW_BUILTUP, CLR) -> 300 m grid -> village ranking vs night lights.

For each plain unit (median slope < 5 deg) with a finished run:
  * runs p6_two_class.py if two_class_patches.geojson is missing
  * rasterises each patch at 10 m (UTM 43N) and drops it into a fixed 300 x 300 m UTM grid
  * a cell counts as a BUILT-UP grid if it holds >= 100 m2 of NEW_BUILTUP, a CLR grid if >= 100 m2 of CLR
Writes (kerala_plain/out/):
  two_class_patches.geojson   all kept patches with class2
  grid_cells.geojson          only cells where change happened
  village_ranking.csv         per unit: grid counts, patches, area, rank, night-light ranks
  summary.json
"""
import csv, json, math, os, re, subprocess, sys, collections
K = '/Users/karan/Desktop/Kerala'; RUNS = f'{K}/dashboard/backend/runs'; O = f'{K}/dashboard/backend/kerala_plain/out'
PIPE = f'{K}/combined_pipeline/pipeline'; PY = '/opt/homebrew/opt/python@3.14/bin/python3.14'
NTL = next((p for p in ('/Users/karan/Desktop/Kerala/Kerala_NTL_Yearly_v2_2023_2026.xlsx', '/Users/karan/Downloads/Kerala_NTL_Yearly_v2_2023_2026.xlsx') if os.path.exists(p)), '')
CELL, PIX, MIN_M2 = 300, 10, 100
os.makedirs(O, exist_ok=True)

# ---------------- UTM 43N (WGS84), Snyder series ----------------
A_, F_ = 6378137.0, 1 / 298.257223563
E2 = F_ * (2 - F_); EP2 = E2 / (1 - E2); K0 = 0.9996; LON0 = math.radians(75)


def _m(phi):
    e4, e6 = E2 * E2, E2 ** 3
    return A_ * ((1 - E2 / 4 - 3 * e4 / 64 - 5 * e6 / 256) * phi - (3 * E2 / 8 + 3 * e4 / 32 + 45 * e6 / 1024) * math.sin(2 * phi)
                 + (15 * e4 / 256 + 45 * e6 / 1024) * math.sin(4 * phi) - (35 * e6 / 3072) * math.sin(6 * phi))


def fwd(lon, lat):
    phi, lam = math.radians(lat), math.radians(lon)
    n = A_ / math.sqrt(1 - E2 * math.sin(phi) ** 2); t = math.tan(phi) ** 2; c = EP2 * math.cos(phi) ** 2
    a = math.cos(phi) * (lam - LON0)
    x = K0 * n * (a + (1 - t + c) * a ** 3 / 6 + (5 - 18 * t + t * t + 72 * c - 58 * EP2) * a ** 5 / 120) + 500000
    y = K0 * (_m(phi) + n * math.tan(phi) * (a * a / 2 + (5 - t + 9 * c + 4 * c * c) * a ** 4 / 24 + (61 - 58 * t + t * t + 600 * c - 330 * EP2) * a ** 6 / 720))
    return x, y


def inv(x, y):
    x -= 500000; m = y / K0
    mu = m / (A_ * (1 - E2 / 4 - 3 * E2 ** 2 / 64 - 5 * E2 ** 3 / 256))
    e1 = (1 - math.sqrt(1 - E2)) / (1 + math.sqrt(1 - E2))
    p1 = mu + (3 * e1 / 2 - 27 * e1 ** 3 / 32) * math.sin(2 * mu) + (21 * e1 ** 2 / 16 - 55 * e1 ** 4 / 32) * math.sin(4 * mu) + (151 * e1 ** 3 / 96) * math.sin(6 * mu)
    n1 = A_ / math.sqrt(1 - E2 * math.sin(p1) ** 2); t1 = math.tan(p1) ** 2; c1 = EP2 * math.cos(p1) ** 2
    r1 = A_ * (1 - E2) / (1 - E2 * math.sin(p1) ** 2) ** 1.5; d = x / (n1 * K0)
    lat = p1 - (n1 * math.tan(p1) / r1) * (d * d / 2 - (5 + 3 * t1 + 10 * c1 - 4 * c1 * c1 - 9 * EP2) * d ** 4 / 24
                                           + (61 + 90 * t1 + 298 * c1 + 45 * t1 * t1 - 252 * EP2 - 3 * c1 * c1) * d ** 6 / 720)
    lon = LON0 + (d - (1 + 2 * t1 + c1) * d ** 3 / 6 + (5 - 2 * c1 + 28 * t1 - 3 * c1 * c1 + 8 * EP2 + 24 * t1 * t1) * d ** 5 / 120) / math.cos(p1)
    return math.degrees(lon), math.degrees(lat)


def rings(g):
    return [g['coordinates']] if g['type'] == 'Polygon' else g['coordinates']


def inside(px, py, ring):
    c = False; n = len(ring); j = n - 1
    for i in range(n):
        xi, yi = ring[i]; xj, yj = ring[j]
        if (yi > py) != (yj > py) and px < (xj - xi) * (py - yi) / (yj - yi + 1e-12) + xi:
            c = not c
        j = i
    return c


def raster_cells(geom):
    """{(cx, cy): m2} of a polygon, sampled at 10 m pixel centres in UTM."""
    out = collections.Counter()
    for poly in rings(geom):
        P = [[fwd(*pt[:2]) for pt in r] for r in poly]
        xs = [p[0] for p in P[0]]; ys = [p[1] for p in P[0]]
        x0 = math.floor(min(xs) / PIX) * PIX + PIX / 2; y0 = math.floor(min(ys) / PIX) * PIX + PIX / 2
        y = y0
        while y <= max(ys):
            x = x0
            while x <= max(xs):
                if inside(x, y, P[0]) and not any(inside(x, y, h) for h in P[1:]):
                    out[(int(x // CELL), int(y // CELL))] += PIX * PIX
                x += PIX
            y += PIX
    if not out:   # sliver: put the whole patch area in the centroid cell
        pts = [fwd(*pt[:2]) for pt in rings(geom)[0][0]]
        cx = sum(p[0] for p in pts) / len(pts); cy = sum(p[1] for p in pts) / len(pts)
        out[(int(cx // CELL), int(cy // CELL))] += PIX * PIX
    return out


def cell_poly(cx, cy):
    c = [inv(cx * CELL, cy * CELL), inv((cx + 1) * CELL, cy * CELL), inv((cx + 1) * CELL, (cy + 1) * CELL), inv(cx * CELL, (cy + 1) * CELL)]
    return {'type': 'Polygon', 'coordinates': [[[round(a, 6), round(b, 6)] for a, b in c + c[:1]]]}


# ---------------- units + runs ----------------
T = [r for r in csv.DictReader(open(f'{K}/pan_kerala/kerala_villages_terrain.csv')) if r['terrain'] == 'plain']
UNIT = {}
for r in T:
    UNIT.setdefault(int(r['village_code']), r)
idx = json.load(open(f'{RUNS}/index.json'))


THR = 0.48


def ensure_p6(job):
    """p7 verifier features + p8 verifier scoring (NEW_BUILTUP / CLR) for one finished run."""
    out = f'{RUNS}/{job}'
    if not os.path.exists(f'{out}/bare_patches.geojson'):
        return
    env = dict(os.environ, OUT_DIR=out, VILLAGES='0', GEE_AUTH='', GEE_PROJECT='project-2485c0af-0bae-45be-b0c')   # unrestricted project
    if not os.path.exists(f'{out}/verifier_features.csv'):
        subprocess.run([PY, 'p7_verifier_features.py'], cwd=PIPE, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    tc = f'{out}/two_class_patches.geojson'
    if os.path.exists(f'{out}/verifier_features.csv') and (not os.path.exists(tc) or 'p_new' not in open(tc).read(4000)):
        subprocess.run([PY, 'p8_apply_verifier.py'], cwd=PIPE, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


jobs = sorted({idx[str(c)] for c in UNIT if str(c) in idx})
if '--no-gee' not in sys.argv:
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(3) as ex:
        list(ex.map(ensure_p6, jobs))

patches, cells = [], {}
pervill = collections.defaultdict(lambda: dict(patches_b=0, patches_c=0, m2_b=0.0, m2_c=0.0, grid_b=set(), grid_c=set()))
ran = set()
for c, r in UNIT.items():
    job = idx.get(str(c))
    fn = f'{RUNS}/{job}/two_class_patches.geojson' if job else None
    if not fn or not os.path.exists(fn):
        continue
    ran.add(c)
for job in jobs:
    fn = f'{RUNS}/{job}/two_class_patches.geojson'
    if not os.path.exists(fn):
        continue
    for f in json.load(open(fn))['features']:
        p = f['properties']; vc = int(p['village_code'])
        if vc not in ran or idx.get(str(vc)) != job:
            continue
        if p.get('p_new') is None or p['p_new'] < THR:
            continue
        cl = p['class2']; p['job'] = job
        v = pervill[vc]
        if cl == 'CLR':
            v['patches_c'] += 1; v['m2_c'] += p['area_m2']
        else:
            v['patches_b'] += 1; v['m2_b'] += p['area_m2']
        for (cx, cy), m2 in raster_cells(f['geometry']).items():
            g = cells.setdefault((cx, cy), dict(builtup_m2=0, clr_m2=0, n=0, villages=set()))
            g['builtup_m2' if cl == 'NEW_BUILTUP' else 'clr_m2'] += m2; g['n'] += 1; g['villages'].add(vc)
        geo = json.loads(json.dumps(f['geometry']), parse_float=lambda x: round(float(x), 6))
        patches.append({'type': 'Feature', 'geometry': geo, 'properties': {k: p.get(k) for k in (
            'id', 'job', 'village', 'village_code', 'src_class', 'class2', 'area_m2', 'score', 'p_new', 'p_clr')}})

# cell class (per cell, using all its patches); village assignment: every village that has a patch in the cell
gfeat = []
for (cx, cy), g in cells.items():
    b, cc = g['builtup_m2'] >= MIN_M2, g['clr_m2'] >= MIN_M2
    if not (b or cc):
        continue
    cls = 'BOTH' if b and cc else ('BUILTUP' if b else 'CLR')
    for vc in g['villages']:
        if b: pervill[vc]['grid_b'].add((cx, cy))
        if cc: pervill[vc]['grid_c'].add((cx, cy))
    gfeat.append({'type': 'Feature', 'geometry': cell_poly(cx, cy), 'properties': {
        'cell': f'{cx}_{cy}', 'class': cls, 'builtup_m2': g['builtup_m2'], 'clr_m2': g['clr_m2'], 'patches': g['n'],
        'villages': sorted(g['villages'])}})

# ---------------- night lights ----------------
def norm(s):
    s = (s or '').lower(); s = re.sub(r'\(.*?\)', '', s); return re.sub(r'[^a-z]', '', s)


ntl = {}
try:
    import openpyxl
    ws = openpyxl.load_workbook(NTL, read_only=True)['Yearly']
    rows = ws.iter_rows(values_only=True); H = next(rows)
    for row in rows:
        d = dict(zip(H, row))
        ntl.setdefault((norm(d['DISTRICT_NAME']), norm(d['VILLAGE_NAME'])), []).append(d)
except Exception as e:
    print('NTL read failed', e)

# ---------------- ranking ----------------
R = []
for c in sorted(ran):
    u = UNIT[c]; v = pervill[c]
    nb, nc = len(v['grid_b']), len(v['grid_c']); nall = len(v['grid_b'] | v['grid_c'])
    raw = u['village_name'] if u['unit_type'] == 'village' else ''
    gj_name = None
    row = dict(village_code=c, name=u['village_name'] or f'{u["unit_type"].title()} {c} ({u["taluk"]})', unit_type=u['unit_type'], district=u['district'], taluk=u['taluk'],
               area_km2=float(u['area_km2']), slope_deg=float(u['median_slope_deg']),
               grid_builtup=nb, grid_clr=nc, grid_total=nall,
               patches_builtup=v['patches_b'], patches_clr=v['patches_c'],
               ha_builtup=round(v['m2_b'] / 1e4, 2), ha_clr=round(v['m2_c'] / 1e4, 2),
               grid_per_km2=round(nall / max(float(u['area_km2']), 0.01), 3))
    m = ntl.get((norm(u['district']), norm(u['village_name'])))
    if m and len(m) == 1:
        d = m[0]
        row.update(ntl_2025=d['ntl_2025'], ntl_2026=d['ntl_2026'], ntl_cagr_pct=d['cagr_23_26_pct'], ntl_slope=d['trend_slope_score'],
                   ntl_score=d['score'], ntl_score_bucket=d['score_bucket'], ntl_rank_score=d['rank_score'], ntl_rank_cagr=d['rank_cagr'], ntl_rank_slope=d['rank_slope'])
    R.append(row)

R.sort(key=lambda r: (-r['grid_total'], -r['grid_builtup'], -(r['ha_builtup'] + r['ha_clr'])))
for i, r in enumerate(R, 1):
    r['rank_construction'] = i
for i, r in enumerate(sorted(R, key=lambda r: (-r['grid_builtup'], -r['ha_builtup'])), 1):
    r['rank_builtup'] = i            # rank by count of NEW BUILT-UP 300 m grids
for i, r in enumerate(sorted(R, key=lambda r: (-r['grid_clr'], -r['ha_clr'])), 1):
    r['rank_clr'] = i                # rank by count of CLEAR-CONSTRUCTION 300 m grids
# NTL rank within the same set of units (by NTL score, high = 1)
withn = sorted([r for r in R if r.get('ntl_score') is not None], key=lambda r: -r['ntl_score'])
for i, r in enumerate(withn, 1):
    r['rank_ntl_in_set'] = i


def spearman(a, b):
    n = len(a)
    if n < 3:
        return None
    ra = {k: i for i, k in enumerate(sorted(range(n), key=lambda i: a[i]))}; rb = {k: i for i, k in enumerate(sorted(range(n), key=lambda i: b[i]))}
    d2 = sum((ra[i] - rb[i]) ** 2 for i in range(n))
    return round(1 - 6 * d2 / (n * (n * n - 1)), 3)


cols = ['rank_construction', 'village_code', 'name', 'unit_type', 'district', 'taluk',
        'grid_builtup', 'rank_builtup', 'grid_clr', 'rank_clr', 'grid_total', 'area_km2', 'slope_deg',
        'grid_per_km2', 'patches_builtup', 'patches_clr', 'ha_builtup', 'ha_clr', 'rank_ntl_in_set', 'ntl_score', 'ntl_score_bucket', 'ntl_cagr_pct',
        'ntl_slope', 'ntl_2025', 'ntl_2026', 'ntl_rank_score', 'ntl_rank_cagr', 'ntl_rank_slope']
with open(f'{O}/village_ranking.csv', 'w', newline='') as fh:
    w = csv.DictWriter(fh, cols, extrasaction='ignore'); w.writeheader(); w.writerows(R)
json.dump({'type': 'FeatureCollection', 'features': patches}, open(f'{O}/two_class_patches.geojson', 'w'))
json.dump({'type': 'FeatureCollection', 'features': gfeat}, open(f'{O}/grid_cells.geojson', 'w'))
cc = collections.Counter(f['properties']['class'] for f in gfeat)
S = dict(units_plain=len(UNIT), units_done=len(ran), patches_builtup=sum(r['patches_builtup'] for r in R), patches_clr=sum(r['patches_clr'] for r in R),
         ha_builtup=round(sum(r['ha_builtup'] for r in R), 1), ha_clr=round(sum(r['ha_clr'] for r in R), 1),
         grid_cells=len(gfeat), grid_builtup=cc['BUILTUP'] + cc['BOTH'], grid_clr=cc['CLR'] + cc['BOTH'], grid_both=cc['BOTH'],
         ntl_matched=len(withn),
         spearman_grid_vs_ntl_score=spearman([r['grid_total'] for r in withn], [r['ntl_score'] for r in withn]),
         spearman_grid_vs_ntl_cagr=spearman([r['grid_total'] for r in withn], [r['ntl_cagr_pct'] or 0 for r in withn]),
         spearman_gridkm2_vs_ntl_score=spearman([r['grid_per_km2'] for r in withn], [r['ntl_score'] for r in withn]))
json.dump(S, open(f'{O}/summary.json', 'w'), indent=1)
S['threshold'] = THR
json.dump(S, open(f'{O}/summary.json', 'w'), indent=1)
# copy for the dashboard (served as static files; no backend restart needed)
import shutil
for dst in (f'{K}/dashboard/frontend/public/kerala', f'{K}/dashboard/frontend/dist/kerala'):
    os.makedirs(dst, exist_ok=True)
    for fn in ('village_ranking.csv', 'two_class_patches.geojson', 'grid_cells.geojson', 'summary.json'):
        shutil.copy(f'{O}/{fn}', f'{dst}/{fn}')
    json.dump(R, open(f'{dst}/village_ranking.json', 'w'))
print(json.dumps(S))
