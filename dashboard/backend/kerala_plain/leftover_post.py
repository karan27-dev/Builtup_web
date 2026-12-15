"""After the 67 leftover rolling runs finish: verifier (LR for 5-7.5 deg, RF for 7.5-10 deg) -> 300 m grids, 300 m2 blocks,
village grids, NTL -> append rows to the merged Excel and write sneha/zz_leftover_karan.geojson for the dashboard build."""
import json, os, sys, csv, math, re, subprocess, collections, shutil
H = os.path.dirname(os.path.abspath(__file__)); K = '/Users/karan/Desktop/Kerala'; RUNS = f'{K}/dashboard/backend/runs'
PIPE = f'{K}/combined_pipeline/pipeline'; PY = '/opt/homebrew/opt/python@3.14/bin/python3.14'
src = open(f'{H}/aggregate.py').read(); NS = {'__file__': f'{H}/aggregate.py'}; exec(src[:src.index('# ---------------- units')], NS)
fwd, inv, raster_cells = NS['fwd'], NS['inv'], NS['raster_cells']
src = open(f'{H}/make_excel.py').read(); NS2 = {'__file__': f'{H}/make_excel.py'}; exec(src[:src.index('# ---- inputs')], NS2)
village_cells = NS2['village_cells']
G = json.load(open(f'{H}/out/leftover_groups.json')); RF = set(G['rf']); CODES = set(G['lr']) | RF
MODEL = {'lr': f'{K}/combined_pipeline/verifier/model_logreg.pkl', 'rf': f'{K}/combined_pipeline/verifier/model_rf.pkl'}
THR = 0.48
jobs = {}
for f in sorted(os.listdir(RUNS)):
    jf = f'{RUNS}/{f}/job.json'
    if f.startswith('2026121') and os.path.exists(jf):
        j = json.load(open(jf))
        if j['status'] == 'done' and set(j['codes']) <= CODES:
            for c in j['codes']: jobs[c] = f
print('units with finished runs', len(jobs), '/', len(CODES))
def verify(job):
    out = f'{RUNS}/{job}'; codes = json.load(open(f'{out}/job.json'))['codes']
    grp = 'rf' if set(codes) <= RF else 'lr'
    env = dict(os.environ, OUT_DIR=out, VILLAGES='0', GEE_AUTH='', GEE_PROJECT='project-2485c0af-0bae-45be-b0c', VERIFIER_MODEL=MODEL[grp])
    if not os.path.exists(f'{out}/verifier_features.csv'):
        subprocess.run([PY, 'p7_verifier_features.py'], cwd=PIPE, env=env, stdout=open(f'{out}/p7.log', 'w'), stderr=subprocess.STDOUT)
    if os.path.exists(f'{out}/verifier_features.csv'):
        subprocess.run([PY, 'p8_apply_verifier.py'], cwd=PIPE, env=env, stdout=open(f'{out}/p8.log', 'w'), stderr=subprocess.STDOUT)
        json.dump({'model': grp, 'file': MODEL[grp]}, open(f'{out}/verifier_used.json', 'w'))
    return job, grp, os.path.exists(f'{out}/two_class_patches.geojson')
from concurrent.futures import ThreadPoolExecutor
with ThreadPoolExecutor(4) as ex:
    for r in ex.map(verify, sorted(set(jobs.values()))): print('verifier', r, flush=True)
# kept patches
feats, cells = [], collections.defaultdict(lambda: dict(b=0.0, c=0.0, v=set()))
cnt = collections.Counter()
for job in sorted(set(jobs.values())):
    fn = f'{RUNS}/{job}/two_class_patches.geojson'
    if not os.path.exists(fn): continue
    for f in json.load(open(fn))['features']:
        p = f['properties']; vc = int(p['village_code'])
        if vc not in CODES or jobs.get(vc) != job or p.get('p_new') is None or p['p_new'] < THR: continue
        cls = p['class2']; cnt[cls] += 1
        feats.append({'type': 'Feature', 'geometry': f['geometry'], 'properties': {'village_code': vc, 'type': 'cleared' if cls == 'CLR' else 'new_built',
                      'p_new': p['p_new'], 'model': 'rf' if vc in RF else 'lr', 'source': 'karan_leftover'}})
        for k, m2 in raster_cells(f['geometry']).items():
            x = cells[k]; x['b' if cls == 'NEW_BUILTUP' else 'c'] += m2; x['v'].add(vc)
print('kept patches', dict(cnt))
json.dump({'type': 'FeatureCollection', 'features': feats}, open(f'{H}/sneha/zz_leftover_karan.geojson', 'w'))
gb, gc = collections.defaultdict(set), collections.defaultdict(set)
for k, x in cells.items():
    for v in x['v']:
        if x['b'] >= 100: gb[v].add(k)
        if x['c'] >= 100: gc[v].add(k)
# 300 m2 blocks
BW, BH, S = 20, 15, 5
cov = collections.defaultdict(collections.Counter); bv = {}
for f in feats:
    g = f['geometry']; cls = 'CLR' if f['properties']['type'] == 'cleared' else 'NEW_BUILTUP'; vc = f['properties']['village_code']
    for poly in ([g['coordinates']] if g['type'] == 'Polygon' else g['coordinates']):
        R = [[fwd(*q[:2]) for q in ring] for ring in poly]; E = [(r[i], r[i + 1]) for r in R for i in range(len(r) - 1)]
        ys = [q[1] for r in R for q in r]; y = math.floor(min(ys) / S) * S + S / 2
        while y < max(ys):
            xs = sorted(x1 + (y - y1) * (x2 - x1) / (y2 - y1) for (x1, y1), (x2, y2) in E if (y1 > y) != (y2 > y))
            for a, b in zip(xs[0::2], xs[1::2]):
                x = math.ceil((a - S / 2) / S) * S + S / 2
                while x < b:
                    kk = (int(x // BW), int(y // BH)); cov[kk][cls] += S * S; bv.setdefault(kk, vc); x += S
            y += S
pb = collections.defaultdict(collections.Counter)
for kk, c in cov.items():
    cls = max(c, key=c.get)
    if c[cls] >= 150: pb[bv[kk]][cls] += 1
# village geometry, terrain, NTL
GEO = collections.defaultdict(list); PROP = {}
for f in json.load(open(f'{K}/kerala_villages.geojson'))['features']:
    c = int(f['properties']['VILLAGE_CODE'])
    if c in CODES: GEO[c].append(f['geometry']); PROP[c] = f['properties']
TER = {int(r['village_code']): r for r in csv.DictReader(open(f'{K}/pan_kerala/kerala_villages_terrain.csv'))}
import openpyxl
def norm(s): s = (s or '').lower(); s = re.sub(r'\(.*?\)', '', s); return re.sub(r'[^a-z]', '', s)
ntl = collections.defaultdict(list)
ws = openpyxl.load_workbook(f'{K}/Kerala_NTL_Yearly_v2_2023_2026.xlsx', read_only=True)['Yearly']; it = ws.iter_rows(values_only=True); HD = next(it)
for row in it:
    d = dict(zip(HD, row)); ntl[(norm(d['DISTRICT_NAME']), norm(d['VILLAGE_NAME']))].append(d)
ROWS = []
for c in sorted(CODES, key=lambda c: (PROP[c]['DISTRICT_NAME'], c)):
    if c not in jobs: continue
    p = PROP[c]; t = TER[c]; name = p['VILLAGE_NAME'] or f'Town {c}'
    m = ntl.get((norm(p['DISTRICT_NAME']), norm(p['VILLAGE_NAME']))) if p['VILLAGE_NAME'] else None
    d = m[0] if m and len(m) == 1 else {}
    area = sum(float(f) for f in [p['AREA_KM2']]) if p['AREA_KM2'] else 0
    ROWS.append(['Kerala', p['DISTRICT_NAME'], p['SUB_DISTRICT_NAME'], name, c, round(float(t['median_slope_deg']), 2), 'Rolling',
                 'Random Forest' if c in RF else 'Logistic regression',
                 d.get('ntl_2023'), d.get('ntl_2024'), d.get('ntl_2025'), d.get('ntl_2026'), d.get('cagr_23_26_pct'), d.get('trend_slope_score'), d.get('score'), None,
                 None, village_cells(GEO[c]), len(gb[c]), len(gc[c]),
                 round(float(p['AREA_KM2']) * 1e6 / 300), pb[c]['NEW_BUILTUP'], pb[c]['CLR'], None])
json.dump(ROWS, open(f'{H}/out/leftover_rows.json', 'w'))
print('rows', len(ROWS), 'built-up grids', sum(r[18] for r in ROWS), 'CLR grids', sum(r[19] for r in ROWS))
if '--write' in sys.argv:
    X = '/Users/karan/Desktop/Kerala_Built_Results_with_plain.xlsx'
    shutil.copy(X, '/private/tmp/claude-501/s/487242193675/scratchpad/backup_before_leftover.xlsx')
    wb = openpyxl.load_workbook(X); ws = wb['All villages']
    have = {ws.cell(r, 5).value for r in range(2, ws.max_row + 1)}
    from copy import copy
    for R in ROWS:
        if R[4] in have: continue
        r = ws.max_row + 1
        for ci, v in enumerate(R, 1):
            cell = ws.cell(r, ci, v); src = ws.cell(2, ci)
            cell.font = copy(src.font); cell.number_format = src.number_format; cell.alignment = copy(src.alignment); cell.border = copy(src.border)
        ws.cell(r, 17).value = f'=IF(R{r}>0,S{r}/R{r},0)'; ws.cell(r, 24).value = f'=IF(U{r}>0,V{r}/U{r},0)'
    # NTL ranking over all rows with a score (1 = highest)
    sc = [(ws.cell(r, 15).value, r) for r in range(2, ws.max_row + 1) if isinstance(ws.cell(r, 15).value, (int, float))]
    for i, (_, r) in enumerate(sorted(sc, key=lambda x: -x[0]), 1): ws.cell(r, 16).value = i
    n = ws.max_row; ws.auto_filter.ref = f'A1:X{n}'
    S = wb['Summary']
    for row in S.iter_rows():
        for cell in row:
            if isinstance(cell.value, str) and cell.value.startswith('='): cell.value = re.sub(r'\$(\d{4})\b', f'${n}', cell.value)
    wb.calculation.fullCalcOnLoad = True; wb.save(X); print('Excel rows now', n - 1)
