"""Research-style map plates for one Kerala district, following the cartographic conventions of the
Bihar Construction Assessment (~/Desktop/GIS): white ground, Helvetica Neue, one sequential hue per meaning,
grey = no activity, full map furniture (title, legend, scale bar, north arrow, locator, source line).
Run with the GIS venv:  ~/Desktop/GIS/Bihar_Construction_Assessment/06_Working_Files/.venv/bin/python s12_map_plates.py"""
import csv, io, json, math, re, datetime, collections
import numpy as np, pandas as pd, geopandas as gpd, requests
from shapely import wkt
from shapely.geometry import shape, Point
from concurrent.futures import ThreadPoolExecutor
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import BoundaryNorm, ListedColormap, LinearSegmentedColormap
from matplotlib.patches import Patch
from matplotlib.lines import Line2D
from matplotlib.backends.backend_pdf import PdfPages
import matplotlib.patheffects as pe
from PIL import Image

ROOT = '/Users/karan/Desktop/Kerala'; DIST = 'Ernakulam'; dl = 'ernakulam'
OUT = f'{ROOT}/district_run/{dl}'; MAPS = f'{OUT}/maps'
import os; os.makedirs(MAPS, exist_ok=True)
plt.rcParams.update({'font.family': 'Helvetica Neue', 'font.size': 9, 'axes.edgecolor': '#52514e', 'savefig.facecolor': 'white'})
INK, INK2, MUTED, NODATA = '#0b0b0b', '#52514e', '#8a8984', '#ecebe7'
BLUE = ['#cde2fb', '#9ec5f4', '#6da7ec', '#3987e5', '#256abf', '#184f95', '#0d366b']
ORANGE = LinearSegmentedColormap.from_list('or', ['#fff3ec', '#fbc4a6', '#f38d5c', '#eb6834', '#b8461c', '#7a2a0c'])
VIOLET = LinearSegmentedColormap.from_list('vi', ['#f1eefc', '#b9b0f0', '#6250d6', '#2e2370'])
TIER = {'A': '#d62728', 'B': '#f28e2b', 'C': '#4e79a7'}
TERR = {'plain': '#e9d8a6', 'rolling': '#94b49f', 'hilly': '#3d5a40'}
HALO = [pe.withStroke(linewidth=2.2, foreground='white')]
CRS = 'EPSG:32643'
SOURCE = ('Data: Google Dynamic World V1, Copernicus Sentinel-1/-2, CHIRPS, Copernicus DEM GLO-30, JRC GSW 1.4, Google Open Buildings v3, '
          'Esri World Imagery Wayback; boundaries: Census village layer. Analysis: Kerala New Built-up Detection, final methodology (no model), Dec 2026.')
MN = ['', 'Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']

# ------------------------------------------------------------------ data
csv.field_size_limit(10 ** 9)
rows = []
r = csv.reader(open(f'{ROOT}/DISTRICT_BOUNDARY.csv', encoding='utf-8-sig')); next(r); next(r)
for row in r:
    if row[3] == 'Kerala': rows.append({'name': row[2], 'geometry': wkt.loads(row[1])})
D = gpd.GeoDataFrame(rows, crs='EPSG:4326').to_crs(CRS)
gj = json.load(open(f'{ROOT}/kerala_villages.geojson'))
V = gpd.GeoDataFrame.from_features([f for f in gj['features'] if f['properties']['DISTRICT_NAME'] == DIST], crs='EPSG:4326').to_crs(CRS)
V['VILLAGE_CODE'] = V['VILLAGE_CODE'].astype(int)
rk = pd.read_csv(f'{OUT}/village_ranking.csv'); ter = pd.read_csv(f'{OUT}/village_terrain.csv')
V = V.merge(ter[['VILLAGE_CODE', 'terrain', 'slope']], on='VILLAGE_CODE', how='left')
V = V.merge(rk.rename(columns={'village_code': 'VILLAGE_CODE'})[['VILLAGE_CODE', 'score', 'new_ha_AB', 'sites_AB', 'tierA', 'tierB', 'tierC', 'rank_in_group']], on='VILLAGE_CODE', how='left')
V['named'] = V['VILLAGE_NAME'].fillna('').str.len() > 0
T = V.dissolve(by='SUB_DISTRICT_NAME').reset_index()
S = pd.read_csv(f'{OUT}/sites_all.csv')
S = gpd.GeoDataFrame(S, geometry=gpd.points_from_xy(S.lon, S.lat), crs='EPSG:4326').to_crs(CRS)
K = S[S.tier.isin(['A', 'B', 'C'])]
imgs = {x['site_id']: x for x in json.load(open(f'{OUT}/site_images.json'))}
vis = json.load(open(f'{OUT}/visual_check_claude.json'))
ov = json.load(open(f'{OUT}/overview_meta.json'))
dist = D[D.name == DIST]

def furniture(ax, scale_km=10, loc=(0.04, 0.05)):
    ax.set_axis_off()
    x0, x1 = ax.get_xlim(); y0, y1 = ax.get_ylim()
    sx = x0 + loc[0] * (x1 - x0); sy = y0 + loc[1] * (y1 - y0); L = scale_km * 1000
    for i in range(2):
        ax.add_patch(plt.Rectangle((sx + i * L / 2, sy), L / 2, (y1 - y0) * 0.006, facecolor=INK if i == 0 else 'white', edgecolor=INK, lw=0.6))
    for frac, lab in ((0, '0'), (0.5, f'{scale_km / 2:g}'), (1, f'{scale_km} km')):
        ax.text(sx + frac * L, sy + (y1 - y0) * 0.014, lab, ha='center', fontsize=7, color=INK2)
    nx, ny = x1 - 0.05 * (x1 - x0), y1 - 0.08 * (y1 - y0)
    ax.annotate('N', xy=(nx, ny), xytext=(nx, ny - 0.07 * (y1 - y0)), ha='center', fontsize=10, fontweight='bold', color=INK,
                arrowprops=dict(arrowstyle='-|>', color=INK, lw=1.4))
def source(fig, extra=''):
    fig.text(0.012, 0.012, SOURCE + (' ' + extra if extra else ''), fontsize=6.3, color=MUTED)
def head(fig, title, sub):
    fig.text(0.015, 0.955, title, fontsize=17, fontweight='bold', color=INK)
    fig.text(0.015, 0.925, sub, fontsize=10.5, color=INK2)
def locator(fig, rect):
    axi = fig.add_axes(rect); D.plot(ax=axi, color='#e6e5e1', edgecolor='white', lw=0.4); dist.plot(ax=axi, color='#e34948'); axi.set_axis_off()
def labels(ax, gdf, col, fs=7):
    for _, rr in gdf.iterrows():
        p = rr.geometry.representative_point()
        ax.text(p.x, p.y, rr[col], fontsize=fs, color=INK, ha='center', style='italic',
                bbox=dict(boxstyle='round,pad=0.1', fc='white', ec='none', alpha=0.65))
tc = collections.Counter(S.tier)
ha_ab = S[S.tier.isin(['A', 'B'])].area_m2.sum() / 1e4
pdf = PdfPages(f'{MAPS}/{DIST}_Map_Plates.pdf')
def save(fig, name, dpi=170):
    fig.savefig(f'{MAPS}/{name}.png', dpi=dpi); pdf.savefig(fig); plt.close(fig)

# ------------------------------------------------------------------ Plate 1: district sheet
fig = plt.figure(figsize=(16.5, 10.5))
head(fig, f'{DIST} district - new construction by village, Feb 2025 to Feb 2026',
     f'{tc["A"]} Tier A and {tc["B"]} Tier B sites   |   {ha_ab:.1f} ha new (A+B)   |   61 villages scored within plain / rolling / hilly groups   |   towns shown for context')
ax = fig.add_axes([0.01, 0.05, 0.62, 0.80])
vn = V[V.named]; vt = V[~V.named]
vt.plot(ax=ax, facecolor='white', edgecolor='#c9c8c3', lw=0.3, hatch='////')
zero = vn[vn.score.fillna(0) <= 0]; pos = vn[vn.score.fillna(0) > 0]
zero.plot(ax=ax, color=NODATA, edgecolor='white', lw=0.3)
br = [0, 40, 55, 70, 85, 100]; cmap = ListedColormap(BLUE[1:6]); norm = BoundaryNorm(br, cmap.N)
pos.plot(ax=ax, column='score', cmap=cmap, norm=norm, edgecolor='white', lw=0.3)
T.boundary.plot(ax=ax, color=INK2, lw=0.9)
for t, s_, m_ in (('C', 10, 'o'), ('B', 34, 'o'), ('A', 70, 'o')):
    g = K[K.tier == t]; ax.scatter(g.geometry.x, g.geometry.y, s=s_, c=TIER[t], edgecolors='white', linewidths=0.6, zorder=6 if t != 'C' else 5)
labels(ax, T, 'SUB_DISTRICT_NAME')
top = vn.sort_values(['score', 'new_ha_AB'], ascending=False).head(5)
for i, (_, rr) in enumerate(top.iterrows(), start=1):
    p = rr.geometry.representative_point()
    ax.scatter(p.x, p.y, s=150, facecolor='none', edgecolor='#e34948', lw=1.6, zorder=7)
    ax.annotate(str(i), (p.x, p.y), xytext=(7, 6), textcoords='offset points', fontsize=9, fontweight='bold', color='#e34948', path_effects=HALO)
h = [Patch(facecolor=BLUE[5 - i], label=f'{br[4 - i]} - {br[5 - i]}') for i in range(5)]
h += [Patch(facecolor=NODATA, label='No A/B site'), Patch(facecolor='white', edgecolor='#c9c8c3', hatch='////', label='Town (outside village scope)')]
h += [Line2D([], [], marker='o', ls='', markerfacecolor=TIER[t], markeredgecolor='white', markersize=ms, label=f'Tier {t} site') for t, ms in (('A', 9), ('B', 7), ('C', 4))]
ax.legend(handles=h, title='Village score (0-100, percentile within terrain group)', loc='upper left', bbox_to_anchor=(0.0, 1.085), ncol=5,
          fontsize=7.5, title_fontsize=8, frameon=False, alignment='left', columnspacing=1.0, handlelength=1.6)
furniture(ax, 10)
locator(fig, [0.54, 0.84, 0.07, 0.14])
axb = fig.add_axes([0.68, 0.58, 0.29, 0.27])
ab = S[S.tier.isin(['A', 'B'])].copy(); ab['jm'] = ab.jump_month.fillna(0).astype(int).astype(str)
months = [f'{y}{m:02d}' for y in (2024, 2025, 2026) for m in range(1, 13) if '202404' <= f'{y}{m:02d}' <= '202611']
cnt = [((ab.jm == m) & (ab.tier == 'A')).sum() for m in months]; cntb = [((ab.jm == m) & (ab.tier == 'B')).sum() for m in months]
xx = np.arange(len(months))
axb.bar(xx, cnt, color=TIER['A'], width=0.75, label='Tier A'); axb.bar(xx, cntb, bottom=cnt, color=TIER['B'], width=0.75, label='Tier B')
axb.axvspan(months.index('202502') - 0.5, months.index('202502') + 0.5, color='#cde2fb', zorder=0); axb.axvspan(months.index('202602') - 0.5, months.index('202602') + 0.5, color='#cde2fb', zorder=0)
axb.text(months.index('202502'), max(np.add(cnt, cntb)) * 0.93, 'Feb 25', ha='center', fontsize=7, color=INK2)
axb.text(months.index('202602') + 0.6, max(np.add(cnt, cntb)) * 0.93, 'Feb 26', ha='center', fontsize=7, color=INK2)
axb.set_xticks(xx[::3]); axb.set_xticklabels([f"{MN[int(m[4:])]} {m[2:4]}" for m in months[::3]], fontsize=7)
axb.set_title('A/B sites by month of change (radar step date)', loc='left', fontsize=10, fontweight='bold', pad=14)
axb.set_ylim(0, max(np.add(cnt, cntb)) * 1.12)
axb.spines[['top', 'right', 'left']].set_visible(False); axb.tick_params(axis='y', left=False, labelleft=True, labelsize=7)
axb.legend(frameon=False, fontsize=7.5, loc='upper left')
axt = fig.add_axes([0.68, 0.06, 0.31, 0.44]); axt.set_axis_off()
L = ['TOP 5 VILLAGES (score, within terrain group)', '']
for i, (_, rr) in enumerate(top.iterrows(), start=1):
    L.append(f"{i}. {rr.VILLAGE_NAME[:22]:<22} {rr.terrain:<8} {rr.new_ha_AB:5.2f} ha  {int(rr.sites_AB)} site{'s' if rr.sites_AB != 1 else ''}")
L += ['', 'SITES BY TERRAIN GROUP              A     B     C', '']
for g in ('plain', 'rolling', 'hilly'):
    ss = K[K.terrain == g]; L.append(f"   {g:<30} {int((ss.tier == 'A').sum()):3d}   {int((ss.tier == 'B').sum()):3d}   {int((ss.tier == 'C').sum()):3d}")
ss = K[K.village == '(town)']; L.append(f"   {'towns':<30} {int((ss.tier == 'A').sum()):3d}   {int((ss.tier == 'B').sum()):3d}   {int((ss.tier == 'C').sum()):3d}")
L += ['', 'KEY FACTS', '',
      f"Raw candidates       {len(S):,}  (>= 2 of 6 signals, >= 400 m2)",
      f"Kept after persist.  {int(S.tier.isin(['A','B','C']).sum())}",
      f"Season compared      Feb 2025 vs Feb 2026 (S2: 34 + 34 scenes)",
      f"Noise baseline       Feb 2021-2024, per pixel (z > 3)",
      f"Villages with A/B    {int((vn.sites_AB.fillna(0) > 0).sum())} of {len(vn)}",
      f"Recall spot check    ~24 new roofs in 8 cells, 0 detected"]
axt.text(0, 1, '\n'.join(L), va='top', family='Menlo', fontsize=7.8, color=INK, linespacing=1.35)
axt.text(0, -0.03, 'A/B sites are candidates until the human Wayback check; no precision figure is claimed.', fontsize=6.8, color=MUTED, transform=axt.transAxes)
source(fig); save(fig, '01_District_Sheet_Village_Score')

# ------------------------------------------------------------------ Plate 2: candidates vs kept (1 km grid)
fig, axs = plt.subplots(1, 2, figsize=(16.5, 9.6)); fig.subplots_adjust(left=0.01, right=0.99, top=0.86, bottom=0.05, wspace=0.02)
head(fig, f'Where the change signals fired - and what survived the persistence test',
     f'Left: all {len(S):,} candidate sites summed on a 1 km grid.  Right: the {int(S.tier.isin(["A","B","C"]).sum())} sites kept as Tier A, B or C.')
xmin, ymin, xmax, ymax = V.total_bounds
nx_, ny_ = int((xmax - xmin) // 1000) + 1, int((ymax - ymin) // 1000) + 1
def grid(gdf):
    G = np.zeros((ny_, nx_))
    ix = ((gdf.geometry.x - xmin) // 1000).astype(int).clip(0, nx_ - 1); iy = ((gdf.geometry.y - ymin) // 1000).astype(int).clip(0, ny_ - 1)
    np.add.at(G, (iy.values, ix.values), gdf.area_m2.values / 1e4)
    return np.ma.masked_less_equal(G, 0)
for ax, (G, cm, lab) in zip(axs, [(grid(S[S.tier == '-']), VIOLET, 'Rejected candidates (ha per km2)'), (None, None, None)]):
    pass
ax = axs[0]
V.plot(ax=ax, color='#f6f5f2', edgecolor='white', lw=0.3)
G = grid(S[S.tier == '-'])
im = ax.imshow(G, origin='lower', extent=(xmin, xmin + nx_ * 1000, ymin, ymin + ny_ * 1000), cmap=VIOLET, norm=matplotlib.colors.LogNorm(vmin=0.04, vmax=max(1, G.max())), zorder=2)
T.boundary.plot(ax=ax, color=INK2, lw=0.6, zorder=3)
cb = fig.colorbar(im, ax=ax, fraction=0.025, pad=0.01, extend='both'); cb.set_label('Rejected by persistence (ha per km2, log)', fontsize=8); cb.ax.tick_params(labelsize=7)
ax.set_title(f"Rejected: {int((S.tier == '-').sum()):,} sites - mostly greenness or bare-soil change with no lasting radar step (crop cuts, replanting, clearing)", loc='left', fontsize=8.5, color=INK2)
furniture(ax, 10)
ax = axs[1]
V.plot(ax=ax, color='#f6f5f2', edgecolor='white', lw=0.3)
T.boundary.plot(ax=ax, color=INK2, lw=0.6)
for t, s_ in (('C', 10), ('B', 34), ('A', 70)):
    g = K[K.tier == t]; ax.scatter(g.geometry.x, g.geometry.y, s=s_, c=TIER[t], edgecolors='white', linewidths=0.6, zorder=5, label=f'Tier {t} ({len(g)})')
ax.legend(frameon=False, fontsize=8, loc='lower right', title='Kept sites', title_fontsize=8.5)
labels(ax, T, 'SUB_DISTRICT_NAME', 6.5)
ax.set_title('Kept: persistent change with radar and optical agreement', loc='left', fontsize=8.5, color=INK2)
furniture(ax, 10)
source(fig); save(fig, '02_Candidates_vs_Kept_1km')

# ------------------------------------------------------------------ Plate 3: latest Esri Wayback imagery with sites
Sess = requests.Session(); Sess.headers['User-Agent'] = 'geo-research-client/1.0'
CFG = Sess.get('https://s3-us-west-2.amazonaws.com/config.maptiles.arcgis.com/waybackconfig.json', timeout=60).json()
REL = sorted([(re.search(r'\d{4}-\d{2}-\d{2}', v['itemTitle']).group(), int(k), v) for k, v in CFG.items() if re.search(r'\d{4}-\d{2}-\d{2}', v['itemTitle'])])
LATEST = REL[-1]
D3 = dist.to_crs('EPSG:3857'); V3 = V.to_crs('EPSG:3857'); K3 = K.to_crs('EPSG:3857'); T3 = T.to_crs('EPSG:3857')
bx0, by0, bx1, by1 = D3.total_bounds; pad = 2000; bx0 -= pad; by0 -= pad; bx1 += pad; by1 += pad
Z = 13; R0 = 6378137 * math.pi; res = 2 * R0 / (256 * 2 ** Z)
c0, c1 = int((bx0 + R0) / res // 256), int((bx1 + R0) / res // 256); r0, r1 = int((R0 - by1) / res // 256), int((R0 - by0) / res // 256)
mos = Image.new('RGB', ((c1 - c0 + 1) * 256, (r1 - r0 + 1) * 256))
def gt(t):
    i, j = t
    try: mos.paste(Image.open(io.BytesIO(Sess.get(LATEST[2]['itemURL'].replace('{level}', str(Z)).replace('{row}', str(j)).replace('{col}', str(i)), timeout=60).content)).convert('RGB'), ((i - c0) * 256, (j - r0) * 256))
    except Exception: pass
with ThreadPoolExecutor(16) as ex: list(ex.map(gt, [(i, j) for i in range(c0, c1 + 1) for j in range(r0, r1 + 1)]))
ext = (c0 * 256 * res - R0, (c1 + 1) * 256 * res - R0, R0 - (r1 + 1) * 256 * res, R0 - r0 * 256 * res)
def capture(lon, lat):
    base = LATEST[2]['metadataLayerUrl'].rstrip('/')
    for lyr in (4, 5, 6, 3):
        try:
            q = Sess.get(f'{base}/{lyr}/query', params=dict(geometry=f'{lon},{lat}', geometryType='esriGeometryPoint', inSR=4326, spatialRel='esriSpatialRelIntersects', outFields='SRC_DATE2', returnGeometry='false', f='json'), timeout=30).json()
            if q.get('features'): return datetime.datetime.fromtimestamp(q['features'][0]['attributes']['SRC_DATE2'] / 1000, datetime.UTC).strftime('%Y-%m-%d')
        except Exception: pass
cent = V.to_crs('EPSG:4326').representative_point()
with ThreadPoolExecutor(10) as ex: capd = list(ex.map(lambda p: capture(p.x, p.y), cent))
cd = sorted(c for c in capd if c); q25, q50, q75 = cd[len(cd) // 4], cd[len(cd) // 2], cd[3 * len(cd) // 4]
recent = sum(c >= '2025-06-01' for c in cd)
fig = plt.figure(figsize=(16.5, 10.5))
head(fig, f'{DIST} on the latest high-resolution imagery, with detected sites',
     f'Esri World Imagery Wayback release {LATEST[0]} (0.3-0.5 m source; shown here at ~19 m).  Capture dates vary by place: median {q50}, middle half {q25} to {q75}; {recent} of {len(cd)} village centres imaged after Jun 2025.')
ax = fig.add_axes([0.01, 0.05, 0.66, 0.84])
ax.imshow(np.asarray(mos), extent=ext, zorder=0)
outside = gpd.GeoDataFrame(geometry=[gpd.GeoSeries([Point(0, 0).buffer(1)]).iloc[0]], crs='EPSG:3857')
from shapely.geometry import box
outside = gpd.GeoDataFrame(geometry=[box(*ext[0::2][:1] + ext[2:3] + ext[1:2] + ext[3:4]).difference(D3.union_all())], crs='EPSG:3857')
outside.plot(ax=ax, color='white', alpha=0.78, zorder=1)
V3.boundary.plot(ax=ax, color='white', lw=0.35, alpha=0.7, zorder=2); D3.boundary.plot(ax=ax, color=INK, lw=1.2, zorder=3)
for t, s_ in (('C', 12), ('B', 40), ('A', 80)):
    g = K3[K3.tier == t]; ax.scatter(g.geometry.x, g.geometry.y, s=s_, c=TIER[t], edgecolors='white', linewidths=0.8, zorder=5, label=f'Tier {t} ({len(g)})')
ax.set_xlim(bx0, bx1); ax.set_ylim(by0, by1)
ax.legend(frameon=True, facecolor='white', edgecolor='none', fontsize=8, loc='lower right', title='Detected sites', title_fontsize=8.5)
furniture(ax, 10)
locator(fig, [0.60, 0.70, 0.06, 0.12])
axh = fig.add_axes([0.71, 0.56, 0.26, 0.28])
yrs = collections.Counter(c[:7] for c in cd)
ks = sorted(yrs); axh.bar(range(len(ks)), [yrs[k] for k in ks], color=BLUE[4], width=0.7)
axh.set_xticks(range(len(ks))); axh.set_xticklabels(ks, rotation=60, fontsize=6.5)
axh.set_title('Wayback capture month at each village centre', loc='left', fontsize=10, fontweight='bold')
axh.spines[['top', 'right']].set_visible(False); axh.tick_params(labelsize=7)
axt = fig.add_axes([0.71, 0.08, 0.27, 0.40]); axt.set_axis_off()
cov = sum(1 for x in imgs.values() if x.get('wb_after_covers_change'))
L = ['IMAGERY USED', '',
     f'Base map        Esri Wayback {LATEST[0]}',
     f'Captures        {cd[0]} to {cd[-1]}',
     f'                median {q50}',
     'Change test     Sentinel-2 / Dynamic World',
     '                Feb 2025 vs Feb 2026, 10 m',
     'Radar           Sentinel-1 VV/VH, monthly',
     '                Apr 2024 - Nov 2026', '',
     'HIGH-RES CHECK OF A/B SITES', '',
     f'A/B sites               {len(imgs)}',
     f'Wayback after-image     {cov} newer than change',
     f'                        {len(imgs) - cov} older (cannot confirm)']
axt.text(0, 1, '\n'.join(L), va='top', family='Menlo', fontsize=7.8, color=INK, linespacing=1.35)
source(fig); save(fig, '03_Latest_Imagery_with_Sites')

# ------------------------------------------------------------------ Plate 4: terrain groups + month selection
fig = plt.figure(figsize=(16.5, 9.6))
head(fig, 'Set-up: terrain groups and the months used', 'Villages are scored within their terrain group. Only months that are dry and clear in all 14 districts are compared year to year.')
ax = fig.add_axes([0.01, 0.06, 0.45, 0.80])
for g, col in TERR.items(): V[V.terrain == g].plot(ax=ax, color=col, edgecolor='white', lw=0.3)
V[~V.named].plot(ax=ax, facecolor='none', edgecolor='#ffffff', hatch='////', lw=0)
T.boundary.plot(ax=ax, color=INK2, lw=0.8); labels(ax, T, 'SUB_DISTRICT_NAME', 6.5)
nc = V[V.named].terrain.value_counts()
ax.legend(handles=[Patch(facecolor=TERR[g], label=f"{g.capitalize()} ({lo}) - {int(nc.get(g, 0))} villages") for g, lo in (('plain', '< 5 deg'), ('rolling', '5-10 deg'), ('hilly', '>= 10 deg'))]
          + [Patch(facecolor='#bbbbbb', hatch='////', edgecolor='white', label='Town (hatched)')],
          title='Median slope (Copernicus DEM 30 m)', loc='upper left', frameon=False, fontsize=8, title_fontsize=8.5)
furniture(ax, 10)
axh = fig.add_axes([0.52, 0.10, 0.46, 0.74])
gm = pd.read_csv(f'{ROOT}/district_run/good_months_by_district.csv').set_index('district')
Mx = gm[[str(m) for m in range(1, 13)]].values
cmh = ListedColormap(['#f6f5f2', '#cde2fb', '#6da7ec', '#256abf', '#0d366b']); axh.imshow(Mx, cmap=cmh, vmin=-0.5, vmax=4.5, aspect='auto')
for i in range(Mx.shape[0]):
    for j in range(12):
        axh.text(j, i, Mx[i, j], ha='center', va='center', fontsize=7.5, color='white' if Mx[i, j] >= 3 else INK, fontweight='bold' if gm.index[i] == DIST else 'normal')
axh.set_xticks(range(12)); axh.set_xticklabels(MN[1:], fontsize=8); axh.set_yticks(range(len(gm))); axh.set_yticklabels(gm.index, fontsize=8)
axh.add_patch(plt.Rectangle((0.5, -0.5), 1, len(gm), fill=False, ec='#e34948', lw=2))
axh.set_title('Years (of 4, 2021-2024) a month had < 50 mm rain and >= 60% cloud-free pixels', loc='left', fontsize=10, fontweight='bold')
axh.text(1, len(gm) + 0.2, 'February: the only month that passes (>= 3 of 4 years) in all 14 districts', color='#e34948', fontsize=8.5, ha='left', va='top')
for s_ in axh.spines.values(): s_.set_visible(False)
source(fig, 'Rain: CHIRPS daily; clouds: Cloud Score+ (cs_cdf >= 0.6).'); save(fig, '04_Terrain_and_Month_Selection')

# ------------------------------------------------------------------ Plates 5+: site evidence (every A/B site), 5 per page
AB = S[S.tier.isin(['A', 'B'])].sort_values(['tier', 'score'], ascending=[True, False]).reset_index(drop=True)
code = {}; n = {'A': 0, 'B': 0}
for _, rr in AB.iterrows(): n[rr.tier] += 1; code[rr.site_id] = f'{rr.tier}-{n[rr.tier]:02d}'
per = 5
for pg in range(0, len(AB), per):
    chunk = AB.iloc[pg:pg + per]
    fig = plt.figure(figsize=(16.5, 3.05 * len(chunk) + 1.3))
    fig.text(0.015, 1 - 0.45 / fig.get_figheight(), f'Site evidence {pg // per + 1} of {math.ceil(len(AB) / per)} - dated before / after imagery for every Tier A and B site',
             fontsize=14, fontweight='bold', color=INK)
    for i, (_, rr) in enumerate(chunk.iterrows()):
        x = imgs.get(rr.site_id, {}); top_ = 1 - (0.95 + i * 3.05) / fig.get_figheight(); hh = 2.55 / fig.get_figheight()
        for j, (k, lab) in enumerate((('wb_before', 'Wayback before'), ('wb_after', 'Wayback after'), ('s2_before', 'Sentinel-2 before'), ('s2_after', 'Sentinel-2 after'))):
            a = fig.add_axes([0.20 + j * 0.2, top_ - hh, 0.19, hh]); a.set_axis_off()
            if x.get(k):
                a.imshow(Image.open(f"{OUT}/images/{x[k]['file']}").convert('RGB').crop((0, 0, 640, 588) if k.startswith('wb') else (0, 0, 480, 428)))
                a.set_title(f"{lab}  {x[k]['date']}", fontsize=8, loc='left', color=INK)
        vv = vis.get(rr.site_id)
        txt = [f'{code[rr.site_id]}  {rr.village}', f'{rr.taluk} | {rr.terrain or "town"}', f'{int(rr.area_m2)} m2 | change {MN[int(str(int(rr.jump_month))[4:])]} {str(int(rr.jump_month))[:4]}' if not pd.isna(rr.jump_month) else '',
               f'signals: {rr.agreeing}', f'radar step {rr.radar_step_db:.1f} dB' if not pd.isna(rr.radar_step_db) else 'radar step n/a',
               'Wayback covers change' if x.get('wb_after_covers_change') else 'Wayback after predates change',
               f'first look: {vv["label"]}' if vv else 'human check: pending', f'lon, lat: {rr.lon:.6f}, {rr.lat:.6f}']
        fig.text(0.015, top_ - 0.02 / fig.get_figheight(), '\n'.join(txt), va='top', fontsize=8, color=INK, family='Helvetica Neue', linespacing=1.45)
        fig.text(0.015, top_ - 0.02 / fig.get_figheight(), ' ', fontsize=1)
        fig.patches.append(plt.Rectangle((0.008, top_ - hh - 0.1 / fig.get_figheight()), 0.004, hh, transform=fig.transFigure, color=TIER[rr.tier]))
    source(fig)
    save(fig, f'05_Site_Evidence_{pg // per + 1:02d}', dpi=130)
pdf.close()
print('plates done', MAPS)
