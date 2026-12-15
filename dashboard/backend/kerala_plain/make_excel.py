"""Kerala plain units -> Excel: village info, 300 m grid counts, verifier scores, night lights."""
import csv, json, math, re, collections, os, sys
sys.path.insert(0, os.path.dirname(__file__))
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from openpyxl.comments import Comment

K = '/Users/karan/Desktop/Kerala'
HERE = os.path.dirname(os.path.abspath(__file__))
OUTX = f'{K}/Kerala_plain_construction_ranking.xlsx'
CELL, MIN_M2, STRIP = 300, 100, 10      # village grid: 300 m cells holding >= 100 m2 of the village (10 m scan strips)

# ---- UTM 43N forward (same as aggregate.py) ----
A_, F_ = 6378137.0, 1 / 298.257223563
E2 = F_ * (2 - F_); EP2 = E2 / (1 - E2); K0 = 0.9996; LON0 = math.radians(75)
def _m(phi):
    e4, e6 = E2 * E2, E2 ** 3
    return A_ * ((1 - E2/4 - 3*e4/64 - 5*e6/256)*phi - (3*E2/8 + 3*e4/32 + 45*e6/1024)*math.sin(2*phi)
                 + (15*e4/256 + 45*e6/1024)*math.sin(4*phi) - (35*e6/3072)*math.sin(6*phi))
def fwd(lon, lat):
    phi, lam = math.radians(lat), math.radians(lon)
    n = A_/math.sqrt(1 - E2*math.sin(phi)**2); t = math.tan(phi)**2; c = EP2*math.cos(phi)**2
    a = math.cos(phi)*(lam - LON0)
    x = K0*n*(a + (1-t+c)*a**3/6 + (5-18*t+t*t+72*c-58*EP2)*a**5/120) + 500000
    y = K0*(_m(phi) + n*math.tan(phi)*(a*a/2 + (5-t+9*c+4*c*c)*a**4/24 + (61-58*t+t*t+600*c-330*EP2)*a**6/720))
    return x, y

def village_cells(geoms):
    """300 m cells (same UTM grid as the change grids) with >= MIN_M2 of the village. Scanline, even-odd (holes ok)."""
    area = collections.Counter()
    for g in geoms:
        polys = [g['coordinates']] if g['type'] == 'Polygon' else g['coordinates']
        for poly in polys:
            R = [[fwd(*p[:2]) for p in ring] for ring in poly]
            E = [(r[i], r[i+1]) for r in R for i in range(len(r)-1)]
            ys = [p[1] for r in R for p in r]
            y = math.floor(min(ys)/STRIP)*STRIP + STRIP/2
            while y < max(ys):
                xs = sorted(x1 + (y-y1)*(x2-x1)/(y2-y1) for (x1, y1), (x2, y2) in E if (y1 > y) != (y2 > y))
                cy = int(y // CELL)
                for a, b in zip(xs[0::2], xs[1::2]):
                    ca, cb = int(a // CELL), int(b // CELL)
                    for cx in range(ca, cb+1):
                        lo, hi = max(a, cx*CELL), min(b, (cx+1)*CELL)
                        if hi > lo:
                            area[(cx, cy)] += (hi-lo)*STRIP
                y += STRIP
    return sum(1 for v in area.values() if v >= MIN_M2)

# ---- inputs ----
T = [r for r in csv.DictReader(open(f'{K}/pan_kerala/kerala_villages_terrain.csv')) if r['terrain'] == 'plain']
UNIT = {}
for r in T: UNIT.setdefault(int(r['village_code']), r)
RANK = {int(r['village_code']): r for r in csv.DictReader(open(f'{HERE}/out/village_ranking.csv'))}
GEO = collections.defaultdict(list)
for f in json.load(open(f'{K}/kerala_villages.geojson'))['features']:
    c = int(f['properties']['VILLAGE_CODE'])
    if c in UNIT: GEO[c].append(f['geometry'])

# kept patches (p_new >= 0.48): mean verifier score per class + branches
BLK = {int(r['village_code']): r for r in csv.DictReader(open(f'{HERE}/out/blocks_per_village.csv'))}
BR = {'NEW_OPEN': 'A', 'DROPPED': 'A', 'NEW_INFILL': 'B', 'REPAINT': 'B', 'NEW_BARE': 'C', 'BARE_LOW': 'C'}
sc = collections.defaultdict(lambda: dict(b=[], c=[], br=set()))
for f in json.load(open(f'{HERE}/out/two_class_patches.geojson'))['features']:
    p = f['properties']; s = sc[int(p['village_code'])]
    (s['c'] if p['class2'] == 'CLR' else s['b']).append(p['p_new']); s['br'].add(BR.get(p['src_class'], '?'))

def norm(s):
    s = (s or '').lower(); s = re.sub(r'\(.*?\)', '', s); return re.sub(r'[^a-z]', '', s)
ntl = collections.defaultdict(list)
ws = openpyxl.load_workbook(f'{K}/Kerala_NTL_Yearly_v2_2023_2026.xlsx', read_only=True)['Yearly']
rows = ws.iter_rows(values_only=True); H = next(rows)
for row in rows:
    d = dict(zip(H, row)); ntl[(norm(d['DISTRICT_NAME']), norm(d['VILLAGE_NAME']))].append(d)

# ---- rows ----
data = []
for c, u in UNIT.items():
    rk = RANK.get(c, {}); s = sc.get(c, dict(b=[], c=[], br=set()))
    m = ntl.get((norm(u['district']), norm(u['village_name']))) if u['unit_type'] == 'village' else None
    d = m[0] if m and len(m) == 1 else {}
    name = u['village_name'] or f"{u['unit_type'].title()} {c} ({u['taluk']})"
    br = '+'.join(sorted(s['br'])) if s['br'] else '-'
    data.append(dict(
        state='Kerala', district=u['district'], sub=u['taluk'], name=name, code=c, utype=u['unit_type'],
        area=float(u['area_km2']), slope=float(u['median_slope_deg']), terrain=u['terrain'],
        model='Logistic regression',
        total=village_cells(GEO[c]), nb=int(rk.get('grid_builtup') or 0), nc=int(rk.get('grid_clr') or 0),
        bb=int(BLK.get(c, {}).get('blocks_builtup') or 0), bc=int(BLK.get(c, {}).get('blocks_clr') or 0),
        sb=round(sum(s['b'])/len(s['b']), 3) if s['b'] else None, scl=round(sum(s['c'])/len(s['c']), 3) if s['c'] else None,
        n23=d.get('ntl_2023'), n24=d.get('ntl_2024'), n25=d.get('ntl_2025'), n26=d.get('ntl_2026'),
        cagr=d.get('cagr_23_26_pct'), nslope=d.get('trend_slope_score'), nscore=d.get('score'),
        nbucket=d.get('score_bucket'), nrank=d.get('rank_score')))
data.sort(key=lambda r: (-r['nb'], -r['nc'], r['district'], r['name']))

# ---- workbook ----
wb = openpyxl.Workbook(); ws = wb.active; ws.title = 'Kerala plain villages'
COLS = [  # header, key | formula, width, number format
    ('State', 'state', 9, None), ('District', 'district', 16, None), ('Sub-district (taluk)', 'sub', 18, None),
    ('Village / town name', 'name', 34, None), ('Village code', 'code', 11, '0'), ('Unit type', 'utype', 14, None),
    ('Area (km²)', 'area', 9, '0.00'), ('Slope (median °)', 'slope', 9, '0.00'), ('Terrain', 'terrain', 9, None),
    ('Model used', 'model', 42, None),
    ('Total 300 m grids in village', 'total', 12, '#,##0'),
    ('New built-up grids (300 m)', 'nb', 12, '#,##0'), ('CLR grids (300 m)', 'nc', 11, '#,##0'),
    ('New built-up patches (300 m² blocks)', 'bb', 12, '#,##0'), ('CLR patches (300 m² blocks)', 'bc', 12, '#,##0'),
    ('Model score – new built-up (mean p)', 'sb', 12, '0.000'), ('Model score – CLR (mean p)', 'scl', 12, '0.000'),
    ('Night lights 2023', 'n23', 10, '0.000'), ('Night lights 2024', 'n24', 10, '0.000'),
    ('Night lights 2025', 'n25', 10, '0.000'), ('Night lights 2026', 'n26', 10, '0.000'),
    ('Night lights CAGR 2023–26 (%)', 'cagr', 11, '0.00'), ('Night lights slope (trend)', 'nslope', 11, '0.00'),
    ('Night lights village built score', 'nscore', 11, '0.000'), ('Night lights score bucket', 'nbucket', 11, None),
    ('Night lights rank (Kerala, of 1,352)', 'nrank', 11, '0'),
    ('Night lights rank (within these 621)', '=NTLRANK', 11, '0'),
    ('% growth of village (new built-up grids ÷ total grids)', '=GROWTH', 13, '0.00%'),
    ('New built-up rank', '=BRANK', 10, '0'), ('CLR rank', '=CRANK', 9, '0'), ('% growth rank', '=GRANK', 10, '0'),
]
L = {k: get_column_letter(i+1) for i, (_, k, _, _) in enumerate(COLS)}
n = len(data); last = n + 1
F = Font(name='Arial', size=10); FB = Font(name='Arial', size=10, bold=True, color='FFFFFF')
HF = PatternFill('solid', fgColor='1F3A5F'); thin = Side(style='thin', color='D0D0D0')
for i, (h, k, w, fmt) in enumerate(COLS, 1):
    c = ws.cell(row=1, column=i, value=h); c.font = FB; c.fill = HF
    c.alignment = Alignment(wrap_text=True, vertical='center', horizontal='center')
    ws.column_dimensions[get_column_letter(i)].width = w
ws.row_dimensions[1].height = 62
for r, d in enumerate(data, 2):
    for i, (h, k, w, fmt) in enumerate(COLS, 1):
        if k == '=NTLRANK':
            v = f'=IF({L["nscore"]}{r}="","",RANK({L["nscore"]}{r},${L["nscore"]}$2:${L["nscore"]}${last},0))'
        elif k == '=GROWTH':
            v = f'=IF({L["total"]}{r}>0,{L["nb"]}{r}/{L["total"]}{r},0)'
        elif k == '=BRANK':
            v = f'=RANK({L["nb"]}{r},${L["nb"]}$2:${L["nb"]}${last},0)'
        elif k == '=CRANK':
            v = f'=RANK({L["nc"]}{r},${L["nc"]}$2:${L["nc"]}${last},0)'
        elif k == '=GRANK':
            g = get_column_letter([x[1] for x in COLS].index('=GROWTH') + 1)
            v = f'=RANK({g}{r},${g}$2:${g}${last},0)'
        else:
            v = d[k]
        c = ws.cell(row=r, column=i, value=v); c.font = F; c.border = Border(bottom=thin)
        if fmt: c.number_format = fmt
ws.freeze_panes = 'E2'; ws.auto_filter.ref = f'A1:{get_column_letter(len(COLS))}{last}'
# totals row
tr = last + 2
ws.cell(row=tr, column=1, value='Total (621 units)').font = Font(name='Arial', size=10, bold=True)
for k in ('total', 'nb', 'nc', 'bb', 'bc'):
    c = ws.cell(row=tr, column=list(L).index(k)+1, value=f'=SUM({L[k]}2:{L[k]}{last})'); c.font = Font(name='Arial', size=10, bold=True); c.number_format = '#,##0'
g = get_column_letter([x[1] for x in COLS].index('=GROWTH') + 1)
c = ws.cell(row=tr, column=[x[1] for x in COLS].index('=GROWTH')+1, value=f'=IF({L["total"]}{tr}>0,{L["nb"]}{tr}/{L["total"]}{tr},0)')
c.font = Font(name='Arial', size=10, bold=True); c.number_format = '0.00%'
ws.cell(row=1, column=list(L).index('total')+1).comment = Comment('300 m cells (UTM 43N grid, same grid as the change grids) that hold at least 100 m² of the village polygon.', 'model')
ws.cell(row=1, column=list(L).index('sb')+1).comment = Comment('Mean verifier probability p_new of the patches kept as NEW BUILT-UP (all kept patches have p ≥ 0.48).', 'model')

# README
rd = wb.create_sheet('README')
notes = [
    ('Scope', '621 plain units of Kerala (median slope < 5°): 260 villages + 321 census towns + 40 statutory towns. Source boundaries: company Census Village Boundary.csv.'),
    ('Change period', 'Jan–Mar 2025 vs Jan–Mar 2026 (Sentinel-2, Sentinel-1, Dynamic World).'),
    ('Model used', 'Candidates from Branch A (Dynamic World open-land rule), Branch B (infill brightness rule), Branch C (bare→building rule). Each candidate is scored by a gradient-boosting classifier (scikit-learn HistGradientBoostingClassifier, ~150 features). Not random forest or logistic regression. The "branches" part of the Model used column lists which branches supplied the kept patches.'),
    ('Threshold', 'A patch is kept when p_new ≥ 0.48 (user-set). A second gradient-boosting model splits kept patches into NEW BUILT-UP or CLR (clear construction).'),
    ('Accuracy', 'Cross-validated on 2,912 labelled patches (grouped by village): precision 0.58 per patch, 0.62 per 300 m grid; recall 0.42 per patch. Roughly 4 in 10 flagged grids may not be real new construction.'),
    ('300 m grids', 'UTM 43N grid. A cell is a new built-up grid if it holds ≥ 100 m² of kept NEW BUILT-UP patches, a CLR grid if ≥ 100 m² of CLR. A cell can be both. Total grids = cells holding ≥ 100 m² of the village.'),
    ('Patches (300 m² blocks)', 'Every detected change is cut into fixed 300 m² blocks (20 m × 15 m, UTM 43N); each 300 m grid holds exactly 300 blocks. A block is new built-up or CLR if at least 150 m² (half) of it is covered by that class.'),
    ('% growth', 'New built-up grids ÷ total 300 m grids of the village (formula).'),
    ('Night lights', 'From Kerala_NTL_Yearly_v2_2023_2026.xlsx (VIIRS monthly avg_rad, yearly). Matched by district + village name; towns are not in that file, so their night-light cells are blank. "Village built score" = the file\'s score column; Kerala rank = its rank_score.'),
    ('Ranks', 'Rank columns are formulas (1 = highest). Ties share a rank.'),
]
rd.column_dimensions['A'].width = 16; rd.column_dimensions['B'].width = 120
for i, (a, b) in enumerate(notes, 1):
    rd.cell(row=i, column=1, value=a).font = Font(name='Arial', size=10, bold=True)
    c = rd.cell(row=i, column=2, value=b); c.font = F; c.alignment = Alignment(wrap_text=True, vertical='top')
wb.calculation.fullCalcOnLoad = True
wb.save(OUTX)
print('saved', OUTX, n, 'rows; ntl matched', sum(1 for d in data if d['nscore'] is not None),
      '; total grids', sum(d['total'] for d in data))
