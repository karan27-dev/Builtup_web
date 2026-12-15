"""All-Kerala dashboard data: plain (our pipeline) + rolling/hilly (Sneha, github snehapal0905/built_pulse results/).
Writes to frontend/{public,dist}/kerala/all/: ranking.json, ranking.csv, summary.json, grid.geojson, blocks/<district>.geojson
Per-village numbers come from the merged Excel (~/Desktop/Kerala_Built_Results_with_plain.xlsx)."""
import json, math, csv, collections, os, glob, shutil, re
import openpyxl
H = os.path.dirname(os.path.abspath(__file__))
src = open(f'{H}/aggregate.py').read(); NS = {'__file__': f'{H}/aggregate.py'}; exec(src[:src.index('# ---------------- units')], NS)
fwd, inv, raster_cells, cell_poly = NS['fwd'], NS['inv'], NS['raster_cells'], NS['cell_poly']
XLSX = '/Users/karan/Downloads/Kerala Builtup change.xlsx'
FRONT = os.path.abspath(f'{H}/../../frontend')
OUT = [f'{FRONT}/public/kerala/all', f'{FRONT}/dist/kerala/all']

# ---------- per-village table ----------
ws = openpyxl.load_workbook(XLSX, read_only=True)['All villages']
rows = ws.iter_rows(values_only=True); HD = list(next(rows)); ix = {h: i for i, h in enumerate(HD)}
def g(r, h): return r[ix[h]]
LEFT = set(sum(json.load(open(f'{H}/out/leftover_groups.json')).values(), [])) if os.path.exists(f'{H}/out/leftover_groups.json') else set()
V = []
for r in rows:
    if not r[4]: continue
    t, b, c = g(r, 'Total village grids'), g(r, 'Total new built-up grids'), g(r, 'Total CLR grids')
    t3, b3, c3 = g(r, 'Total village (300 m² patches)'), g(r, 'New built-up (300 m² patches)'), g(r, 'CLR (300 m² patches)')
    V.append(dict(village_code=int(r[4]), name=r[3], district=r[1], taluk=r[2], slope=r[5], terrain=r[6], model=r[7],
                  source='Karan (plain run)' if r[6] == 'Plain' else ('Karan (leftover rolling run)' if int(r[4]) in LEFT else 'Sneha (built_pulse)'),
                  grid_village=t, grid_builtup=b, grid_clr=c, growth_pct=round(100 * b / t, 2) if t else 0,
                  p300_village=t3, p300_builtup=b3, p300_clr=c3, growth300_pct=round(100 * b3 / t3, 4) if t3 else 0,
                  ntl_2023=g(r, 'Night lights 2023'), ntl_2024=g(r, 'Night lights 2024'), ntl_2025=g(r, 'Night lights 2025'), ntl_2026=g(r, 'Night lights 2026'),
                  ntl_cagr_pct=g(r, 'Night lights CAGR 2023–26 (%)'), ntl_slope=g(r, 'Night lights slope (trend)'),
                  ntl_score=g(r, 'Night lights village built score'), ntl_rank=g(r, 'Night lights ranking (1 = highest)')))
V.sort(key=lambda v: (-v['grid_builtup'], -v['grid_clr'], -v['growth_pct'], v['name']))
for i, v in enumerate(V, 1): v['rank_builtup'] = i
for i, v in enumerate(sorted(V, key=lambda v: (-v['grid_clr'], -v['grid_builtup'])), 1): v['rank_clr'] = i
for i, v in enumerate(sorted(V, key=lambda v: (-v['growth_pct'], -v['grid_builtup'])), 1): v['rank_growth'] = i
DIST = {v['village_code']: v['district'] for v in V}
TERR = {v['village_code']: v['terrain'] for v in V}

# ---------- 300 m grid cells ----------
cells = collections.defaultdict(lambda: dict(b=0.0, c=0.0, v=set(), src=set()))
for f in json.load(open(f'{H}/out/grid_cells.geojson'))['features']:
    p = f['properties']; cx, cy = map(int, p['cell'].split('_')); x = cells[(cx, cy)]
    x['b'] += p['builtup_m2']; x['c'] += p['clr_m2']; x['v'] |= set(p['villages']); x['src'].add('plain')
SN = sorted(glob.glob(f'{H}/sneha/*.geojson'))
sneha_patches = []
for fn in SN:
    for f in json.load(open(fn))['features']:
        p = f['properties']; typ = p.get('change_type') or p.get('type')
        cls = 'CLR' if typ == 'cleared' else 'NEW_BUILTUP'; vc = int(p['village_code'])
        if vc not in DIST: continue
        sneha_patches.append((f['geometry'], cls, vc))
        for k, m2 in raster_cells(f['geometry']).items():
            x = cells[k]; x['b' if cls == 'NEW_BUILTUP' else 'c'] += m2; x['v'].add(vc); x['src'].add('karan' if 'leftover' in fn else 'sneha')
gfeat = []
for (cx, cy), x in cells.items():
    bb, cc = x['b'] >= 100, x['c'] >= 100
    if not (bb or cc): continue
    vs = sorted(x['v'])
    gfeat.append({'type': 'Feature', 'geometry': cell_poly(cx, cy), 'properties': {
        'cell': f'{cx}_{cy}', 'class': 'BOTH' if bb and cc else ('BUILTUP' if bb else 'CLR'),
        'builtup_m2': round(x['b']), 'clr_m2': round(x['c']), 'villages': vs,
        'district': DIST.get(vs[0]), 'terrain': TERR.get(vs[0]), 'source': '+'.join(sorted(x['src']))}})

# ---------- 300 m2 blocks (20 m x 15 m), plain from out/blocks.geojson, Sneha computed the same way ----------
BW, BH, S, MIN = 20, 15, 5, 150
blocks = collections.defaultdict(list)
for f in json.load(open(f'{H}/out/blocks.geojson'))['features']:
    p = f['properties']; d = DIST.get(p['villages'][0]) if p['villages'] else None
    if d: blocks[d].append({'type': 'Feature', 'geometry': f['geometry'], 'properties': {'c': 'B' if p['class2'] == 'NEW_BUILTUP' else 'C', 'g': p['grid'], 'v': p['villages'][0], 'm': p['cover_m2']}})
cov = collections.defaultdict(collections.Counter); bv = {}
for geom, cls, vc in sneha_patches:
    polys = [geom['coordinates']] if geom['type'] == 'Polygon' else geom['coordinates']
    for poly in polys:
        R = [[fwd(*q[:2]) for q in ring] for ring in poly]
        E = [(r[i], r[i + 1]) for r in R for i in range(len(r) - 1)]
        ys = [q[1] for r in R for q in r]; y = math.floor(min(ys) / S) * S + S / 2
        while y < max(ys):
            xs = sorted(x1 + (y - y1) * (x2 - x1) / (y2 - y1) for (x1, y1), (x2, y2) in E if (y1 > y) != (y2 > y))
            for a, b in zip(xs[0::2], xs[1::2]):
                x = math.ceil((a - S / 2) / S) * S + S / 2
                while x < b:
                    k = (int(x // BW), int(y // BH)); cov[k][cls] += S * S; bv.setdefault(k, vc); x += S
            y += S
nb = collections.Counter()
for (bx, by), c in cov.items():
    cls = max(c, key=c.get)
    if c[cls] < MIN: continue
    pts = [inv(bx * BW, by * BH), inv((bx + 1) * BW, by * BH), inv((bx + 1) * BW, (by + 1) * BH), inv(bx * BW, (by + 1) * BH)]
    vc = bv[(bx, by)]; nb[cls] += 1
    blocks[DIST[vc]].append({'type': 'Feature', 'geometry': {'type': 'Polygon', 'coordinates': [[[round(a, 6), round(b, 6)] for a, b in pts + pts[:1]]]},
                             'properties': {'c': 'B' if cls == 'NEW_BUILTUP' else 'C', 'g': f'{bx * BW // 300}_{by * BH // 300}', 'v': vc, 'm': c[cls]}})

# ---------- summary ----------
bt = collections.defaultdict(lambda: dict(villages=0, grid_village=0, grid_builtup=0, grid_clr=0, p300_builtup=0, p300_clr=0))
for v in V:
    for k in (v['terrain'], 'All'):
        x = bt[k]; x['villages'] += 1
        for f in ('grid_village', 'grid_builtup', 'grid_clr', 'p300_builtup', 'p300_clr'): x[f] += v[f] or 0
for x in bt.values(): x['growth_pct'] = round(100 * x['grid_builtup'] / x['grid_village'], 2) if x['grid_village'] else 0
cnt = collections.Counter(f['properties']['class'] for f in gfeat)
summary = dict(by_terrain=bt, map_grid_cells=len(gfeat), map_grid_builtup=cnt['BUILTUP'] + cnt['BOTH'], map_grid_clr=cnt['CLR'] + cnt['BOTH'],
               blocks_builtup=sum(1 for fs in blocks.values() for f in fs if f['properties']['c'] == 'B'),
               blocks_clr=sum(1 for fs in blocks.values() for f in fs if f['properties']['c'] == 'C'),
               districts={d: len(fs) for d, fs in sorted(blocks.items())},
               note='Plain (<5°): Karan pipeline, Jan–Mar 2025 vs 2026, verifier p ≥ 0.48. Rolling/hilly: Sneha built_pulse (LR 5–7.5°, RF ensemble v3 7.5°+), Nov–Mar seasons. Grid = 300 m × 300 m UTM 43N cell with ≥ 100 m² of the change.')
for o in OUT:
    os.makedirs(f'{o}/blocks', exist_ok=True)
    json.dump(V, open(f'{o}/ranking.json', 'w'))
    json.dump(summary, open(f'{o}/summary.json', 'w'), indent=1)
    json.dump({'type': 'FeatureCollection', 'features': gfeat}, open(f'{o}/grid.geojson', 'w'), separators=(',', ':'))
    for d, fs in blocks.items():
        json.dump({'type': 'FeatureCollection', 'features': fs}, open(f'{o}/blocks/{re.sub("[^A-Za-z]", "_", d)}.geojson', 'w'), separators=(',', ':'))
    with open(f'{o}/ranking.csv', 'w', newline='', encoding='utf-8-sig') as fh:
        w = csv.DictWriter(fh, fieldnames=list(V[0].keys())); w.writeheader(); w.writerows(V)
print(json.dumps({k: summary[k] for k in ('map_grid_cells', 'map_grid_builtup', 'map_grid_clr', 'blocks_builtup', 'blocks_clr', 'districts')}))
print(json.dumps(bt['All']), V[0]['name'], V[0]['grid_builtup'])
