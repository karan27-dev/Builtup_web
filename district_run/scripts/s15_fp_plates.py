"""False-positive (rejected candidates) map and rejected-site audit plates, Bihar cartographic style.
Run with ~/Desktop/GIS/Bihar_Construction_Assessment/06_Working_Files/.venv/bin/python"""
import json, csv, collections
import numpy as np, pandas as pd, geopandas as gpd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from PIL import Image
exec(open('/Users/karan/Desktop/Kerala/district_run/scripts/s12_map_plates.py').read().split('# ------------------------------------------------------------------ Plate 1')[0].replace("pdf = PdfPages(f'{MAPS}/{DIST}_Map_Plates.pdf')", "pdf = PdfPages(f'{MAPS}/{DIST}_False_Positive_Audit.pdf')"))
AD = f'{OUT}/rejected_audit'
R = S[S.tier == '-'].copy()
def reason(r):
    if str(r.radar_check) == 'False': return 'No lasting radar step'
    if str(r.ndvi_check) == 'False': return 'Greenness recovered'
    if str(r.dw_check) == 'False': return 'Built-up probability fell back'
    return 'Radar not measurable, other checks failed'
R['reason'] = R.apply(reason, axis=1)
R['optical_only'] = ~R.agreeing.fillna('').str.contains('vv|ratio')
RC = {'No lasting radar step': '#6250d6', 'Greenness recovered': '#2a9d8f', 'Built-up probability fell back': '#e9c46a', 'Radar not measurable, other checks failed': '#8a8984'}
A = pd.read_csv(f'{AD}/rejected_audit_labels.csv')
A = gpd.GeoDataFrame(A, geometry=gpd.points_from_xy(A.lon, A.lat), crs='EPSG:4326').to_crs(CRS)
LAB = {'BLD': ('New building visible', '#d62728', 'o', 70), 'UNC': ('Unclear, possible new roof', '#f28e2b', 'o', 45),
       'CLR': ('Land cleared / site preparation', '#b8461c', 's', 40), 'VEG': ('Crop, plantation or wetland change', '#3d8b3d', '^', 40),
       'WAT': ('Water', '#4e79a7', 'v', 40), 'NC': ('No visible change', '#8a8984', 'x', 30), 'OLD': ('Cannot judge (image too old)', '#cfcfcf', '.', 30)}
cnt = collections.Counter(A.label); judge = len(A) - cnt['OLD']

# ---------------- Plate 6: false-positive map ----------------
fig, axs = plt.subplots(1, 2, figsize=(16.5, 10.2)); fig.subplots_adjust(left=0.01, right=0.99, top=0.85, bottom=0.05, wspace=0.03)
head(fig, f'False positives: the {len(R):,} rejected candidates, and what a sample of them really was',
     f'Left: every rejected candidate coloured by the persistence check that rejected it.  Right: 150 randomly drawn rejected sites, labelled on dated Esri Wayback before/after imagery.')
ax = axs[0]
V.plot(ax=ax, color='#f6f5f2', edgecolor='white', lw=0.3); T.boundary.plot(ax=ax, color=INK2, lw=0.6)
rc = R.reason.value_counts()
for k in rc.index[::-1]:
    g = R[R.reason == k]; ax.scatter(g.geometry.x, g.geometry.y, s=2.2, c=RC[k], alpha=0.75, linewidths=0, zorder=3)
ax.legend(handles=[Line2D([], [], marker='o', ls='', markersize=6, markerfacecolor=RC[k], markeredgecolor='none', label=f'{k} ({rc[k]:,})') for k in rc.index],
          loc='lower right', frameon=False, fontsize=7.8, title='Why the site was rejected', title_fontsize=8.5)
oo = int(R.optical_only.sum())
ax.set_title(f'{oo:,} of {len(R):,} rejected sites ({100 * oo / len(R):.0f}%) had only optical signals agreeing (no radar signal at all)', loc='left', fontsize=8.5, color=INK2)
labels(ax, T, 'SUB_DISTRICT_NAME', 6.5); furniture(ax, 10)
ax = axs[1]
V.plot(ax=ax, color='#f6f5f2', edgecolor='white', lw=0.3); T.boundary.plot(ax=ax, color=INK2, lw=0.6)
for k in ('OLD', 'NC', 'WAT', 'VEG', 'CLR', 'UNC', 'BLD'):
    g = A[A.label == k]; nm, col, mk, sz = LAB[k]
    ax.scatter(g.geometry.x, g.geometry.y, s=sz, c=col, marker=mk, edgecolors='white' if mk not in ('x', '.') else None, linewidths=0.6, zorder=5,
               label=f'{nm} ({len(g)})')
ax.legend(loc='lower right', frameon=False, fontsize=7.8, title='Audit label (150 random rejected sites)', title_fontsize=8.5)
ax.set_title(f'Of the {judge} sites that could be judged, {cnt["BLD"]} showed a new building and {cnt["CLR"]} a cleared plot', loc='left', fontsize=8.5, color=INK2)
furniture(ax, 10)
source(fig); save(fig, '06_False_Positives_and_Audit_Map')

# ---------------- Plate 7: audit result chart + estimate ----------------
import math
def wilson(x, n, z=1.96):
    p = x / n; d = 1 + z * z / n; c = (p + z * z / (2 * n)) / d; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d; return c - h, c + h
fig = plt.figure(figsize=(16.5, 9.0))
head(fig, 'Rejected-site audit: how many real buildings did the persistence test throw away?',
     f'Simple random sample of 150 of the {len(R):,} rejected candidates. Before = latest Wayback capture before Feb 2025; after = newest capture (release 2026-11-18).')
axb = fig.add_axes([0.20, 0.12, 0.30, 0.68])
order = ['BLD', 'UNC', 'CLR', 'VEG', 'WAT', 'NC']
vals = [cnt[k] / judge * 100 for k in order]
bars = axb.barh([LAB[k][0] for k in order][::-1], vals[::-1], color=[LAB[k][1] for k in order][::-1], height=0.62)
for b, k in zip(bars, order[::-1]):
    axb.text(b.get_width() + 0.6, b.get_y() + b.get_height() / 2, f'{cnt[k]}  ({cnt[k] / judge * 100:.0f}%)', va='center', fontsize=9, color=INK)
axb.set_xlabel(f'Share of the {judge} judgeable sites (%)', fontsize=9); axb.spines[['top', 'right']].set_visible(False); axb.tick_params(labelsize=9)
axb.set_title(f'{cnt["OLD"]} more sites could not be judged: their newest Wayback image predates Dec 2025', loc='left', fontsize=9, color=INK2)
axt = fig.add_axes([0.55, 0.10, 0.43, 0.72]); axt.set_axis_off()
lines = ['ESTIMATE FOR ALL REJECTED SITES (95% Wilson interval)', '']
for lab, keys in (('New building', ['BLD']), ('New building or possible roof', ['BLD', 'UNC']), ('Building or cleared plot', ['BLD', 'UNC', 'CLR'])):
    x = sum(cnt[k] for k in keys); lo, hi = wilson(x, judge)
    lines.append(f'{lab:<31} {100 * x / judge:5.1f}%  ({100 * lo:.1f}-{100 * hi:.1f}%)')
    lines.append(f'{"":<31} ~{len(R) * x / judge:,.0f} sites  ({len(R) * lo:,.0f}-{len(R) * hi:,.0f})')
    lines.append('')
lines += ['COMPARE', '', f'Accepted as Tier A + B            {tc["A"] + tc["B"]}', f'Accepted as Tier C                {tc["C"]}', '',
          'READING', '',
          'Most rejections were right: crop, plantation and wetland',
          'changes, or nothing visible. But roughly 5-7% of rejected',
          'sites are real new buildings - about 10x more than the',
          '67 sites we accepted. Another ~20% are cleared plots that',
          'may become buildings; they had no radar step yet.', '',
          'Main cause: the radar persistence rule (2 sigma, >= 3',
          'months in a row, >= 80% of months) is too strict for',
          'small buildings under or near tree canopy.']
axt.text(0, 1, '\n'.join(lines), va='top', family='Menlo', fontsize=8.6, color=INK, linespacing=1.4)
source(fig, 'Labels by visual inspection of dated Wayback chips; a second reviewer is recommended.'); save(fig, '07_Rejected_Audit_Result')

# ---------------- Plates 8+: every audited site, 15 per page ----------------
for pg in range(0, 150, 15):
    fig = plt.figure(figsize=(16.5, 11.7))
    fig.text(0.015, 0.965, f'Rejected-site audit {pg // 15 + 1} of 10 - Wayback before / after with capture dates', fontsize=14, fontweight='bold', color=INK)
    for i, (_, r) in enumerate(A.iloc[pg:pg + 15].iterrows()):
        c, rr = i % 5, i // 5
        for j, t in enumerate(('before', 'after')):
            ax = fig.add_axes([0.01 + c * 0.198 + j * 0.096, 0.72 - rr * 0.29, 0.093, 0.131]); ax.set_axis_off()
            ax.imshow(Image.open(f"{AD}/chips/R{int(r.k):03d}_{t}.jpg"))
            ax.set_title(f"{t} {r[t]}", fontsize=6.5, loc='left', color=INK2)
        nm, col, _, _ = LAB[r.label]
        fig.text(0.01 + c * 0.198, 0.72 - rr * 0.29 - 0.006, f"R{int(r.k):03d} {str(r.village)[:16]} | {int(r.area_m2)} m2", fontsize=7, color=INK, va='top')
        fig.text(0.01 + c * 0.198, 0.72 - rr * 0.29 - 0.024, nm, fontsize=7.2, color=col, fontweight='bold', va='top')
    source(fig); save(fig, f'08_Rejected_Audit_{pg // 15 + 1:02d}', dpi=120)
pdf.close(); print('fp plates done')
