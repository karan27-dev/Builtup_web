"""Customer-targeting plates: recent construction (Nov 2025 -> Nov 2026) in three categories, Bihar cartographic style."""
import csv, json, collections
import numpy as np, pandas as pd, geopandas as gpd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.colors import BoundaryNorm, ListedColormap
from PIL import Image
exec(open('/Users/karan/Desktop/Kerala/district_run/scripts/s12_map_plates.py').read().split('# ------------------------------------------------------------------ Plate 1')[0].replace("pdf = PdfPages(f'{MAPS}/{DIST}_Map_Plates.pdf')", "pdf = PdfPages(f'{MAPS}/{DIST}_Recent_Targets.pdf')"))
TG = pd.read_csv(f'{OUT}/targets/targets_all_5736.csv')
TG = gpd.GeoDataFrame(TG, geometry=gpd.points_from_xy(TG.lon, TG.lat), crs='EPSG:4326').to_crs(CRS)
R = TG[TG.source == 'recent']
CC = {'NEW_BUILDING': ('New building', '#d62728', 26), 'POSSIBLE_ROOF': ('Possible new roof', '#f28e2b', 16), 'SITE_PREP': ('Site preparation (cleared, bare)', '#8c564b', 5)}
j = gpd.sjoin(R[['category', 'area_m2', 'geometry']], V[['VILLAGE_CODE', 'geometry']], predicate='within')
agg = j.groupby('VILLAGE_CODE').agg(n=('category', 'size'), ha=('area_m2', lambda s: s.sum() / 1e4)).reset_index()
VV_ = V.merge(agg, on='VILLAGE_CODE', how='left').fillna({'n': 0, 'ha': 0})
VV_['dens'] = VV_.n / (VV_.geometry.area / 1e6)
fig = plt.figure(figsize=(16.5, 10.5))
nb, pr, sp = (R.category == 'NEW_BUILDING').sum(), (R.category == 'POSSIBLE_ROOF').sum(), (R.category == 'SITE_PREP').sum()
head(fig, f'{DIST} - where construction is happening now (Nov 2025 to Nov 2026)',
     f'{nb} new buildings  |  {pr} possible new roofs  |  {sp} sites cleared for construction  |  latest cloud-free Sentinel-2 scenes: 23-28 Nov 2026, ~10:56 IST')
ax = fig.add_axes([0.01, 0.05, 0.62, 0.80])
br = [0, 0.5, 1, 2, 4, 8, 100]; cmap = ListedColormap(['#fff3ec', '#fbc4a6', '#f38d5c', '#eb6834', '#b8461c', '#7a2a0c']); norm = BoundaryNorm(br, cmap.N)
VV_.plot(ax=ax, column='dens', cmap=cmap, norm=norm, edgecolor='white', lw=0.3)
T.boundary.plot(ax=ax, color=INK2, lw=0.9)
for c in ('SITE_PREP', 'POSSIBLE_ROOF', 'NEW_BUILDING'):
    g = R[R.category == c]; nm, col, s_ = CC[c]
    ax.scatter(g.geometry.x, g.geometry.y, s=s_, c=col, edgecolors='white' if c != 'SITE_PREP' else 'none', linewidths=0.5, zorder=6 if c == 'NEW_BUILDING' else 5, alpha=0.95 if c != 'SITE_PREP' else 0.6)
labels(ax, T, 'SUB_DISTRICT_NAME')
h = [Patch(facecolor=cmap(i), label=f'{br[i]:g} - {br[i + 1]:g}' if i < 5 else f'> {br[i]:g}') for i in range(6)]
h += [Line2D([], [], marker='o', ls='', markerfacecolor=CC[c][1], markeredgecolor='white', markersize=ms, label=f'{CC[c][0]} ({(R.category == c).sum()})') for c, ms in (('NEW_BUILDING', 8), ('POSSIBLE_ROOF', 6.5), ('SITE_PREP', 4))]
ax.legend(handles=h, title='Recent targets per km2 (village polygons)', loc='upper left', bbox_to_anchor=(0.0, 1.085), ncol=5, fontsize=7.5, title_fontsize=8, frameon=False, columnspacing=1.0, handlelength=1.6)
furniture(ax, 10); locator(fig, [0.54, 0.84, 0.07, 0.14])
axb = fig.add_axes([0.68, 0.62, 0.29, 0.22])
lab = ['Feb 2025 -> Feb 2026\n(main set, re-classified)', 'Nov 2025 -> Nov 2026\n(recent detection)']
M = TG[TG.source == 'main']
left = np.zeros(2)
for c in ('NEW_BUILDING', 'POSSIBLE_ROOF', 'SITE_PREP'):
    vals = np.array([(M.category == c).sum(), (R.category == c).sum()])
    axb.barh(lab, vals, left=left, color=CC[c][1], label=CC[c][0], height=0.55); left += vals
for i, v in enumerate(left): axb.text(v + 40, i, f'{int(v):,}', va='center', fontsize=8.5)
axb.set_title('Targets in the three categories', loc='left', fontsize=10, fontweight='bold'); axb.legend(frameon=False, fontsize=7.5, loc='upper center', bbox_to_anchor=(0.5, -0.18), ncol=3)
axb.spines[['top', 'right']].set_visible(False); axb.tick_params(labelsize=8)
axt = fig.add_axes([0.68, 0.06, 0.31, 0.48]); axt.set_axis_off()
vr = pd.read_csv(f'{OUT}/targets/villages_RECENT_ranking.csv')
vr = vr[vr.village != '(town)'].head(10)
L = ['TOP 10 VILLAGES - RECENT TARGETS        NB   ROOF  PREP', '']
for i, (_, r) in enumerate(vr.iterrows(), 1):
    L.append(f"{i:>2}. {r.village[:22]:<22} {r.taluk[:12]:<12} {r.new_building:4d} {r.possible_roof:5d} {r.site_prep:5d}")
tw = pd.read_csv(f'{OUT}/targets/villages_RECENT_ranking.csv'); tw = tw[tw.village == '(town)']
L += ['', f"Towns (all taluks)                       {tw.new_building.sum():4d} {tw.possible_roof.sum():5d} {tw.site_prep.sum():5d}", '',
      'HOW EACH SITE WAS CLASSIFIED', '',
      'cleared: NDVI down >= 0.12 and bare-soil index up >= 0.08,',
      '         in BOTH Oct and Nov (2025 vs 2026), clear pixels only',
      'then radar VV change:  >= 2 dB  -> new building',
      '                      0.3-2 dB  -> possible new roof',
      '                       < 0.3 dB -> site preparation', '',
      'SPOT CHECK (36 random recent sites, dated S2 scenes)', '',
      'decided: 17 correct, 4 wrong; 15 unclear at 10 m / haze']
axt.text(0, 1, '\n'.join(L), va='top', family='Menlo', fontsize=7.6, color=INK, linespacing=1.35)
source(fig, 'Targets: targets/targets_RECENT_Nov2025_Nov2026.csv, KML for field teams: targets/targets_RECENT.kml.'); save(fig, '09_Recent_Construction_Targets')
for k in (1, 2, 3):
    fig = plt.figure(figsize=(16.5, 11.6))
    fig.text(0.015, 0.965, f'Recent targets spot check {k} of 3 - Sentinel-2 single scenes, before (Nov 2025) and latest (Nov 2026), date and time on each image', fontsize=13, fontweight='bold', color=INK)
    a = fig.add_axes([0.01, 0.04, 0.98, 0.9]); a.set_axis_off(); a.imshow(Image.open(f'{OUT}/recent_check_v2/sheet_{k}.jpg'))
    source(fig); save(fig, f'10_Recent_Spot_Check_{k}', dpi=130)
pdf.close(); print('done')
