"""Research-style plates for the DW-only pilot (6 plain villages, Ernakulam), Bihar GIS conventions.
Plate 0  overview: Ernakulam villages, the 6 pilot villages, summary table
Plate 1-6 one per village: latest Esri Wayback mosaic, village boundary, detected patches, key numbers, 3 example before/after pairs
Plate 7  evaluation: calibration, funnel, patch-sample precision, block confusion matrices
Run with the GIS venv. Output: dw_pilot/final/maps/*.png and PDF_Reports/7_DW_Pilot/DW_Pilot_Map_Plates.pdf"""
import csv, io, json, math, os, collections, re, requests
import numpy as np, pandas as pd, geopandas as gpd
from shapely import wkt
from shapely.geometry import shape, box
from concurrent.futures import ThreadPoolExecutor
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
import matplotlib.patheffects as pe
from PIL import Image
ROOT = '/Users/karan/Desktop/Kerala'; P = f'{ROOT}/district_run/ernakulam/dw_pilot'; O = f'{P}/final/maps'; os.makedirs(O, exist_ok=True)
PD = f'{ROOT}/district_run/ernakulam/PDF_Reports/7_DW_Pilot'; os.makedirs(PD, exist_ok=True)
plt.rcParams.update({'font.family': 'Helvetica Neue', 'font.size': 9, 'axes.edgecolor': '#52514e', 'savefig.facecolor': 'white'})
INK, INK2, MUTED, NODATA = '#0b0b0b', '#52514e', '#8a8984', '#ecebe7'
RED, BLUE, ORANGE = '#d62728', '#256abf', '#f28e2b'
HALO = [pe.withStroke(linewidth=2.4, foreground='white')]
SOURCE = ('Data: Google Dynamic World V1 (built probability), Copernicus Sentinel-2, Esri World Imagery Wayback; boundaries: Census village layer. '
          'Analysis: Kerala New Built-up Detection, Dynamic World-only pilot (run-3 rule), Dec 2026.')
VIL = {627965: ('Karukutty', 'KRK'), 627964: ('Parakkadavu', 'PKD'), 627981: ('Kunnukara', 'KNK'), 627951: ('Kizhakkambalam', 'KZB'),
       627966: ('Mookkannoor', 'MKN'), 627995: ('Edavanakkad', 'EDV')}
# ---------------- data
csv.field_size_limit(10 ** 9)
rows = []; r = csv.reader(open(f'{ROOT}/DISTRICT_BOUNDARY.csv', encoding='utf-8-sig')); next(r); next(r)
for row in r:
    if row[3] == 'Kerala': rows.append({'name': row[2], 'geometry': wkt.loads(row[1])})
DK = gpd.GeoDataFrame(rows, crs='EPSG:4326').to_crs('EPSG:3857'); EK = DK[DK.name == 'Ernakulam']
gj = json.load(open(f'{ROOT}/kerala_villages.geojson'))
VE = gpd.GeoDataFrame.from_features([f for f in gj['features'] if f['properties']['DISTRICT_NAME'] == 'Ernakulam'], crs='EPSG:4326').to_crs('EPSG:3857')
VE['VILLAGE_CODE'] = VE['VILLAGE_CODE'].astype(int)
PV = VE[VE.VILLAGE_CODE.isin(VIL)].copy(); PV['vname'] = PV.VILLAGE_CODE.map(lambda c: VIL[c][0])
PA = gpd.read_file(f'{P}/final/patches_all.geojson').to_crs('EPSG:3857')
PA['area_m2'] = PA['area_m2'].astype(float)
for c_ in ('wayback_before', 'wayback_after'): PA[c_] = PA[c_].astype(str).str[:10]
cnt = pd.read_csv(f'{P}/run3/counts.csv').set_index('village')
S = requests.Session(); S.headers['User-Agent'] = 'geo-research-client/1.0'
CFG = S.get('https://s3-us-west-2.amazonaws.com/config.maptiles.arcgis.com/waybackconfig.json', timeout=60).json()
REL = sorted([(re.search(r'\d{4}-\d{2}-\d{2}', v['itemTitle']).group(), int(k), v) for k, v in CFG.items() if re.search(r'\d{4}-\d{2}-\d{2}', v['itemTitle'])])
LATEST = REL[-1]; R0 = 6378137 * math.pi
def mosaic(b, Z):
    res = 2 * R0 / (256 * 2 ** Z)
    c0, c1 = int((b[0] + R0) / res // 256), int((b[2] + R0) / res // 256); r0, r1 = int((R0 - b[3]) / res // 256), int((R0 - b[1]) / res // 256)
    mos = Image.new('RGB', ((c1 - c0 + 1) * 256, (r1 - r0 + 1) * 256), (235, 235, 235))
    def gt(t):
        i, j = t
        try: mos.paste(Image.open(io.BytesIO(S.get(LATEST[2]['itemURL'].replace('{level}', str(Z)).replace('{row}', str(j)).replace('{col}', str(i)), timeout=60).content)).convert('RGB'), ((i - c0) * 256, (j - r0) * 256))
        except Exception: pass
    with ThreadPoolExecutor(16) as ex: list(ex.map(gt, [(i, j) for i in range(c0, c1 + 1) for j in range(r0, r1 + 1)]))
    return np.asarray(mos), (c0 * 256 * res - R0, (c1 + 1) * 256 * res - R0, R0 - (r1 + 1) * 256 * res, R0 - r0 * 256 * res)
def furniture(ax, scale_km, loc=(0.04, 0.05), col=INK, bg=True):
    x0, x1 = ax.get_xlim(); y0, y1 = ax.get_ylim(); sx = x0 + loc[0] * (x1 - x0); sy = y0 + loc[1] * (y1 - y0); L = scale_km * 1000
    if bg: ax.add_patch(plt.Rectangle((sx - 0.015 * (x1 - x0), sy - 0.015 * (y1 - y0)), L + 0.06 * (x1 - x0), 0.06 * (y1 - y0), fc='white', ec='none', alpha=0.85, zorder=8))
    for i in range(2):
        ax.add_patch(plt.Rectangle((sx + i * L / 2, sy), L / 2, (y1 - y0) * 0.007, facecolor=INK if i == 0 else 'white', edgecolor=INK, lw=0.6, zorder=9))
    for frac, lab in ((0, '0'), (0.5, f'{scale_km / 2:g}'), (1, f'{scale_km:g} km')):
        ax.text(sx + frac * L, sy + (y1 - y0) * 0.016, lab, ha='center', fontsize=7, color=INK, zorder=9)
    nx, ny = x1 - 0.05 * (x1 - x0), y1 - 0.09 * (y1 - y0)
    ax.annotate('N', xy=(nx, ny), xytext=(nx, ny - 0.07 * (y1 - y0)), ha='center', fontsize=11, fontweight='bold', color=col,
                arrowprops=dict(arrowstyle='-|>', color=col, lw=1.6), path_effects=HALO, zorder=9)
    ax.set_axis_off()
def head(fig, t, s):
    fig.text(0.015, 0.955, t, fontsize=17, fontweight='bold', color=INK); fig.text(0.015, 0.925, s, fontsize=10.5, color=INK2)
def source(fig): fig.text(0.012, 0.012, SOURCE, fontsize=6.3, color=MUTED)
pdf = PdfPages(f'{PD}/DW_Pilot_Map_Plates.pdf')
def save(fig, name): fig.savefig(f'{O}/{name}.png', dpi=170); pdf.savefig(fig); plt.close(fig)
# ---------------- plate 0: overview
fig = plt.figure(figsize=(16.5, 10.5))
tot_ha = PA.area_m2.sum() / 1e4
head(fig, 'Dynamic World-only pilot: six plain villages of Ernakulam district',
     f'{len(PA)} new built-up candidate patches, {tot_ha:.1f} ha, Jan-Mar 2025 vs Jan-Mar 2026  |  plain terrain (slope < 5°)  |  Aluva, Paravur, Kunnathunad and Kochi taluks')
ax = fig.add_axes([0.01, 0.05, 0.58, 0.83])
VE.plot(ax=ax, color=NODATA, edgecolor='white', lw=0.35)
PV.plot(ax=ax, color=BLUE, edgecolor='white', lw=0.6)
EK.boundary.plot(ax=ax, color=INK, lw=1.1)
for _, v in PV.iterrows():
    p = v.geometry.representative_point(); dy = {'Mookkannoor': -2500, 'Karukutty': 2200}.get(v.vname, 0); dx = {'Mookkannoor': 3500}.get(v.vname, 0)
    ax.text(p.x + dx, p.y + dy, v.vname, fontsize=8.5, fontweight='bold', color=INK, ha='center', path_effects=HALO)
furniture(ax, 10)
axi = fig.add_axes([0.50, 0.70, 0.08, 0.17]); DK.plot(ax=axi, color='#e6e5e1', edgecolor='white', lw=0.4); EK.plot(ax=axi, color=RED); axi.set_axis_off()
axt = fig.add_axes([0.62, 0.30, 0.36, 0.55]); axt.set_axis_off()
axt.text(0, 1.0, 'Pilot villages', fontsize=12, fontweight='bold', color=INK, va='top')
hdr = ['Village', 'Taluk', 'Area km²', 'Patches', 'New ha', 'ha / km²']
tal = {627965: 'Aluva', 627964: 'Aluva', 627981: 'Paravur', 627951: 'Kunnathunad', 627966: 'Aluva', 627995: 'Kochi'}
y = 0.92
for j, h in enumerate(hdr): axt.text([0, 0.30, 0.50, 0.66, 0.80, 0.93][j], y, h, fontsize=9, fontweight='bold', color=INK2, va='top', ha='left' if j < 2 else 'right')
for c, (n, ab) in VIL.items():
    y -= 0.07; a = PV[PV.VILLAGE_CODE == c].geometry.area.iloc[0] / 1e6 * math.cos(math.radians(10.1)) ** 2
    g = PA[PA.village == n]; ha = g.area_m2.sum() / 1e4
    for j, val in enumerate([n, tal[c], f'{a:.1f}', f'{len(g)}', f'{ha:.1f}', f'{ha / a:.2f}']):
        axt.text([0, 0.30, 0.50, 0.66, 0.80, 0.93][j], y, val, fontsize=9.5, color=INK, va='top', ha='left' if j < 2 else 'right')
y -= 0.12
for s in ['Why these villages: all six are in the plain terrain group (mean slope < 5°), so terrain',
          'does not distort the satellite signal; they span inland (Aluva, Kunnathunad), river',
          '(Paravur) and coastal (Kochi) settings and low to high building activity.',
          '', 'Rule (run 3): DW built median Jan-Mar 2025 < 0.30; Jan-Mar 2026 median rises',
          '>= 0.15; Feb-Feb rise >= 0.15; rise holds in >= 2 of Jan/Feb/Mar 2026; trees fall;',
          'patch >= 4 pixels (400 m²).']:
    axt.text(0, y, s, fontsize=8.8, color=INK2, va='top'); y -= 0.045
source(fig); save(fig, '00_Pilot_Overview')
# ---------------- village plates
lab3 = {r['pid']: r['label'] for r in csv.DictReader(open(f'{P}/run3/labels_claude.csv'))}
for c, (n, ab) in VIL.items():
    v = PV[PV.VILLAGE_CODE == c]; g = PA[PA.village == n].copy()
    b = v.total_bounds; pad = 300; bb = (b[0] - pad, b[1] - pad, b[2] + pad, b[3] + pad)
    span = max(bb[2] - bb[0], bb[3] - bb[1]); Z = 16 if span < 9000 else 15
    img, ext = mosaic(bb, Z)
    fig = plt.figure(figsize=(16.5, 10.5))
    ha = g.area_m2.sum() / 1e4
    head(fig, f'{n}: new built-up candidates from Dynamic World, 2025 to 2026',
         f'{len(g)} patches, {ha:.1f} ha  |  base map Esri Wayback {LATEST[0]} (capture dates vary)  |  red = detected patch (ring size = area)')
    ax = fig.add_axes([0.01, 0.05, 0.60, 0.84])
    ax.imshow(img, extent=ext, zorder=0)
    outside = gpd.GeoDataFrame(geometry=[box(ext[0], ext[2], ext[1], ext[3]).difference(v.union_all())], crs='EPSG:3857')
    outside.plot(ax=ax, color='white', alpha=0.72, zorder=1)
    v.boundary.plot(ax=ax, color='white', lw=2.6, zorder=2); v.boundary.plot(ax=ax, color=INK, lw=1.0, zorder=3)
    g.plot(ax=ax, facecolor=RED, edgecolor='none', alpha=0.9, zorder=4)
    cen = g.geometry.centroid
    ax.scatter(cen.x, cen.y, s=np.clip(g.area_m2 / 25, 25, 500), facecolors='none', edgecolors='#ffeb3b', linewidths=1.2, zorder=5)
    top = g[g.wayback_after.ne(g.wayback_before) & g.wayback_after.ne('') & g.wayback_after.ne('nan')].sort_values('area_m2', ascending=False).head(3)
    for _, t in top.iterrows():
        p = t.geometry.centroid; ax.text(p.x + 60, p.y + 60, t['id'], fontsize=8, fontweight='bold', color='white', path_effects=[pe.withStroke(linewidth=2.5, foreground=INK)], zorder=6)
    ax.set_xlim(bb[0], bb[2]); ax.set_ylim(bb[1], bb[3])
    furniture(ax, 1 if span < 7000 else 2)
    axi = fig.add_axes([0.52, 0.72, 0.08, 0.15]); EK.plot(ax=axi, color='#e6e5e1', edgecolor=INK2, lw=0.5); v.plot(ax=axi, color=RED); axi.set_axis_off()
    # side panel
    st = cnt.loc[n]
    axt = fig.add_axes([0.64, 0.60, 0.34, 0.30]); axt.set_axis_off()
    L = [('KEY NUMBERS', True), (f'Village area              {v.geometry.area.iloc[0] / 1e6 * math.cos(math.radians(10.1)) ** 2:.1f} km²', False),
         (f'Candidate patches         {len(g)}  ({ha:.1f} ha)', False), (f'  of which base < 0.2      {int(st.conf_base_lt_020) / 100:.1f} ha (was clearly empty)', False),
         (f'Pending (Nov-Nov only)    {int(st.pending_nov) / 100:.1f} ha (confirm Feb 2027)', False), ('', False),
         ('RULE FUNNEL (pixels)', True), (f'base < 0.30            {int(st.s1_base_lt_030):>8,}', False), (f'rise >= 0.15           {int(st.s2_rise_015):>8,}', False),
         (f'+ Feb-Feb >= 0.15      {int(st.s3_feb_check):>8,}', False), (f'+ holds 2 of 3 months  {int(st.s4_persist):>8,}', False),
         (f'+ trees fall           {int(st.s5_trees_fall):>8,}', False), (f'+ patch >= 4 px        {int(st.s6_patch_ge4):>8,}', False)]
    yy = 1.0
    for s_, bold in L:
        axt.text(0, yy, s_, fontsize=9.5 if not bold else 10, fontweight='bold' if bold else 'normal', color=INK if bold else INK2, va='top', family='Helvetica Neue' if bold else 'Menlo'); yy -= 0.075
    # example before/after (3 largest) cropped from cards
    for k, (_, t) in enumerate(top.iterrows()):
        f = f"{P}/final/cards/{t['id']}.jpg"
        if not os.path.exists(f): continue
        cimg = Image.open(f); bef = cimg.crop((8, 50, 236, 278)); aft = cimg.crop((244, 50, 472, 278))
        for m, (im, lb) in enumerate(((bef, f"before {t['wayback_before']}"), (aft, f"latest {t['wayback_after']}"))):
            a2 = fig.add_axes([0.64 + m * 0.085 + (k % 2) * 0.18, 0.31 - (k // 2) * 0.25, 0.08, 0.13]); a2.imshow(im); a2.set_xticks([]); a2.set_yticks([])
            a2.set_title(lb, fontsize=6.5, color=INK2, pad=2)
            for s_ in a2.spines.values(): s_.set_color('#c9c8c3')
        fig.text(0.64 + (k % 2) * 0.18, 0.455 - (k // 2) * 0.25, f"{t['id']}  {int(t['area_m2']):,} m²", fontsize=8.5, fontweight='bold', color=INK)
    fig.text(0.64, 0.035, 'Yellow outline in the examples = detected patch. Full card for every patch: PDF_Reports/7_DW_Pilot/<village>_all_patches.pdf', fontsize=7.2, color=MUTED)
    source(fig); save(fig, f'{list(VIL).index(c) + 1:02d}_{n}')
    print(n, len(g), flush=True)
# ---------------- evaluation plate
fig = plt.figure(figsize=(16.5, 10.5))
head(fig, 'How good is the Dynamic World-only rule? Four independent checks',
     'Blind visual labelling on Esri Wayback (0.3-0.5 m) before (Feb 2025) and latest (Dec 2025 - Apr 2026) captures; Sentinel-2 used where Wayback is older')
# a calibration
cal = pd.read_csv(f'{P}/calib/points_labelled.csv'); cal['bu'] = cal.label.isin(['ROOF', 'PART', 'PAVED'])
sh = cal.groupby('bin').bu.mean() * 100
a = fig.add_axes([0.05, 0.53, 0.25, 0.32]); a.bar(range(6), sh.values, color=BLUE, width=0.7)
a.set_xticks(range(6)); a.set_xticklabels(['0-0.1', '0.1-0.2', '0.2-0.3', '0.3-0.4', '0.4-0.5', '≥0.5'], fontsize=8)
for i, vv in enumerate(sh.values): a.text(i, vv + 1.5, f'{vv:.0f}%', ha='center', fontsize=8.5, color=INK)
a.set_ylim(0, 70); a.set_ylabel('pixels with roof / paved (%)'); a.set_xlabel('DW P(built), median Jan-Mar 2025')
a.set_title('a  What P(built) means on the ground (72 random pixels)', loc='left', fontsize=10.5, fontweight='bold'); a.spines[['top', 'right']].set_visible(False)
# b funnel (all villages)
fz = cnt[['s1_base_lt_030', 's2_rise_015', 's3_feb_check', 's4_persist', 's5_trees_fall', 's6_patch_ge4']].sum()
a = fig.add_axes([0.40, 0.53, 0.23, 0.32]); labs = ['rise ≥ 0.15', '+ Feb check', '+ holds 2 of 3', '+ trees fall', '+ ≥ 4 px']
vals = fz.values[1:] / 100
a.barh(range(5)[::-1], vals, color=BLUE, height=0.65)
for i, vv in enumerate(vals): a.text(vv + 3, 4 - i, f'{vv:,.0f} ha', va='center', fontsize=8.5)
a.set_yticks(range(5)[::-1]); a.set_yticklabels(labs, fontsize=8.5); a.set_xlim(0, max(vals) * 1.25); a.set_xlabel('area (ha), 6 villages')
a.text(0, 1.02, f'start: {fz.values[0] / 100:,.0f} ha with base < 0.30', transform=a.transAxes, fontsize=8.5, color=INK2)
a.set_title('b  Rule funnel: the 0.15 rise does the work', loc='left', fontsize=10.5, fontweight='bold', pad=18); a.spines[['top', 'right']].set_visible(False)
# c patch sample precision
lab = pd.read_csv(f'{P}/run3/labels_claude.csv'); lab = lab[lab.label != 'UNC']; cc = lab.label.value_counts()
order = ['NEW', 'CLR', 'NEAR', 'VEG', 'NC']; names = ['new building', 'cleared site', 'new bldg next to patch', 'trees cut / planted', 'no visible change']
cols = [RED, ORANGE, '#f6c28b', '#94b49f', NODATA]
a = fig.add_axes([0.71, 0.53, 0.26, 0.32]); left = 0
for o, nm, cl in zip(order, names, cols):
    vv = cc.get(o, 0); a.barh(0, vv, left=left, color=cl, height=0.5); a.text(left + vv / 2, 0, str(vv), ha='center', va='center', fontsize=9, color='white' if o in ('NEW', 'CLR') else INK)
    left += vv
a.set_xlim(0, left); a.set_yticks([]); a.set_xlabel(f'random sample of detected patches (n = {len(lab)})')
a.legend([plt.Rectangle((0, 0), 1, 1, color=cl) for cl in cols], names, fontsize=7.5, frameon=False, loc='upper left', bbox_to_anchor=(0.0, -0.28), ncol=3)
k1 = cc.get('NEW', 0); k3 = k1 + cc.get('CLR', 0) + cc.get('NEAR', 0)
a.set_title(f'c  Patch precision: {k1 / len(lab):.0%} new building, {k3 / len(lab):.0%} construction-related', loc='left', fontsize=10.5, fontweight='bold')
for s_ in ('top', 'right', 'left'): a.spines[s_].set_visible(False)
# d/e block confusion matrices
B = pd.read_csv(f'{P}/eval/blocks_labelled.csv')
for k, (nm, pos) in enumerate((('new building + cleared site', ('NEW', 'CLR')), ('new building only', ('NEW',)))):
    t = B.truth.isin(pos); p = B.pred == 1
    tp, fp, fn, tn = int((t & p).sum()), int((~t & p).sum()), int((t & ~p).sum()), int((~t & ~p).sum())
    pr = tp / (tp + fp) if tp + fp else 0; rc = tp / (tp + fn) if tp + fn else 0; f1 = 2 * pr * rc / (pr + rc) if pr + rc else 0
    a = fig.add_axes([0.06 + k * 0.33, 0.08, 0.17, 0.30]); M = np.array([[tp, fn], [fp, tn]])
    a.imshow(np.array([[1, 0.35], [0.35, 0.15]]), cmap='Blues', vmin=0, vmax=1.2)
    for i in range(2):
        for j in range(2): a.text(j, i, f"{['TP', 'FN', 'FP', 'TN'][i * 2 + j]}\n{M[i, j]}", ha='center', va='center', fontsize=12, fontweight='bold', color='white' if (i, j) == (0, 0) else INK)
    a.set_xticks([0, 1]); a.set_xticklabels(['detected', 'not detected']); a.set_yticks([0, 1]); a.set_yticklabels(['change\n(truth)', 'no change\n(truth)'])
    a.set_title(f"{'d' if k == 0 else 'e'}  Blocks: {nm}", loc='left', fontsize=10.5, fontweight='bold')
    fig.text(0.24 + k * 0.33, 0.25, '\n'.join(f'{k_:<10}{v_:.2f}' for k_, v_ in (('Precision', pr), ('Recall', rc), ('F1', f1), ('Accuracy', (tp + tn) / len(B)))), fontsize=10.5, family='Menlo', color=INK, va='center')
fig.text(0.70, 0.31, 'How the checks were made', fontsize=10.5, fontweight='bold', color=INK)
for i, s_ in enumerate(['a  72 random pixels, 12 per P(built) bin, labelled blind on Wayback Feb 2025.',
                        'c  40 random detected patches (38 judgeable), labelled blind on before/latest.',
                        'd,e 18 random 300 m cells (3 per village) = 162 blocks of 100 m,',
                        '     every new roof or cleared site marked blind; then compared',
                        '     with blocks holding >= 1 detected pixel. 10 blocks had change.',
                        '', 'Limits: one labeller (Claude), small samples (wide error bars);',
                        'Wayback latest is Dec 2025 - Apr 2026, so changes after that are',
                        'not visible; DW alone cannot tell tree cutting from construction.']):
    fig.text(0.70, 0.28 - i * 0.025, s_, fontsize=8.3, color=INK2)
source(fig); save(fig, '07_Evaluation')
pdf.close(); print('plates done')
