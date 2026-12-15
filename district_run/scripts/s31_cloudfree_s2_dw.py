"""District x month matrices (years passed out of 2021-2025) for Sentinel-2, Sentinel-1, Dynamic World and all three.
Run with the GIS venv. Output: district_run/statewide_months/"""
import os, pandas as pd, numpy as np, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
from matplotlib.patches import Rectangle
from matplotlib.backends.backend_pdf import PdfPages
ROOT = '/Users/karan/Desktop/Kerala/district_run'; OUT = f'{ROOT}/statewide_months'; os.makedirs(OUT, exist_ok=True)
plt.rcParams.update({'font.family': 'Helvetica Neue', 'font.size': 9, 'axes.edgecolor': '#52514e', 'savefig.facecolor': 'white'})
INK, INK2, MUTED = '#0b0b0b', '#52514e', '#8a8984'
MN = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
R = pd.read_csv(f'{ROOT}/month_sensor_check.csv')
R['s2_ok'] = (R.clear_share >= 0.6).astype(int); R['s1_ok'] = (R.s1_n >= 2).astype(int); R['dw_ok'] = (R.dw_n >= 3).astype(int); R['all_ok'] = R.s2_ok * R.dw_ok
NY = R.year.nunique(); NEED = 4
CM = ListedColormap(['#f6f5f2', '#e3eefc', '#9ec5f4', '#6da7ec', '#256abf', '#0d366b'])
PAN_OLD = [('s2_ok', 'a  Sentinel-2 optical (cloud-free)', '>= 60% pixels cloud-free (Cloud Score+ cs_cdf >= 0.6) - no rain rule'),
       ('s1_ok', 'b  Sentinel-1 radar VV + VH', 'radar sees through cloud: >= 2 acquisitions per pixel only'),
       ('dw_ok', 'c  Dynamic World probability', '>= 3 cloud-free DW observations per pixel in the month'),
       ('all_ok', 'd  Cloud-free for optical + Dynamic World', 'a and c cloud-free in the same year (radar ignores cloud)')]
PAN = [('s2_ok', 'a  Sentinel-2 cloud-free image', '>= 60% of pixels cloud-free in the month (Cloud Score+ cs_cdf >= 0.6)'),
       ('dw_ok', 'b  Dynamic World on the cloud-free Sentinel-2', '>= 3 cloud-free DW observations per pixel in the month')]
def matrix(col):
    p = R.groupby(['district', 'month'])[col].sum().unstack().reindex(columns=range(1, 13))
    return p.loc[sorted(p.index, reverse=False)]
def panel(ax, col, title, rule):
    M = matrix(col); ds = list(M.index)
    ax.imshow(M.values, cmap=CM, vmin=-0.5, vmax=5.5, aspect='auto')
    for i in range(M.shape[0]):
        for j in range(12):
            v = int(M.values[i, j]); ax.text(j, i, v, ha='center', va='center', fontsize=7, color='white' if v >= 4 else INK2)
    common = [m for m in range(1, 13) if (M[m] >= NEED).all()]
    for m in common:
        ax.add_patch(Rectangle((m - 1.5, -0.5), 1, len(ds), fill=False, ec='#d62728', lw=2, zorder=5))
    ax.set_xticks(range(12)); ax.set_xticklabels(MN, fontsize=7.5)
    ax.set_yticks(range(len(ds))); ax.set_yticklabels(ds, fontsize=7.5)
    ax.tick_params(length=0)
    for s in ax.spines.values(): s.set_visible(False)
    ax.set_xticks(np.arange(-0.5, 12), minor=True); ax.set_yticks(np.arange(-0.5, len(ds)), minor=True)
    ax.grid(which='minor', color='white', lw=1.2); ax.tick_params(which='minor', length=0)
    ax.set_title(title, loc='left', fontsize=10.5, fontweight='bold', color=INK, pad=20)
    ax.text(0, 1.02, rule, transform=ax.transAxes, fontsize=7.5, color=INK2)
    ok = ', '.join(MN[m - 1] for m in common) or 'none'
    ax.text(0, -0.09, f'Good in all 14 districts (>= {NEED} of {NY} years): {ok}', transform=ax.transAxes, fontsize=8.5, color='#d62728', fontweight='bold')
    return common
fig = plt.figure(figsize=(14, 7.4))
fig.text(0.04, 0.94, 'Kerala: cloud-free months per district - Sentinel-2 and Dynamic World', fontsize=16, fontweight='bold', color=INK)
fig.text(0.04, 0.905, f'Cell = number of years (2021-2025, out of {NY}) in which the month passed the test for that district.  '
         f'A month is good for a district if it passes in >= {NEED} of {NY} years; red box = good in all 14 districts.', fontsize=9.5, color=INK2)
res = {}
for k, (col, t, rule) in enumerate(PAN):
    ax = fig.add_axes([0.11 + k * 0.47, 0.14, 0.36, 0.62])
    res[col] = panel(ax, col, t, rule)
cax = fig.add_axes([0.70, 0.86, 0.22, 0.016])
cb = fig.colorbar(plt.cm.ScalarMappable(cmap=CM, norm=matplotlib.colors.Normalize(-0.5, 5.5)), cax=cax, orientation='horizontal', ticks=range(6))
cax.set_title('years passed (of 5)', fontsize=8, color=INK2, loc='left'); cb.outline.set_visible(False); cax.tick_params(labelsize=7.5, length=0)
fig.text(0.04, 0.02, 'Data: Copernicus Sentinel-2 SR with Google Cloud Score+ (cs_cdf); '
         'Google Dynamic World V1. District means at 1 km. Analysis: Kerala New Built-up Detection, Dec 2026.', fontsize=7, color=MUTED)
fig.savefig(f'{OUT}/Month_Matrix_CloudFree_S2_DW.png', dpi=170)
# page 2: the raw values behind the tests (median over 2021-2025)
fig2, axs = plt.subplots(1, 4, figsize=(16, 6.4))
fig2.subplots_adjust(left=0.08, right=0.98, top=0.8, bottom=0.12, wspace=0.55)
fig2.text(0.02, 0.94, 'The values behind the tests (median of 2021-2025, district mean)', fontsize=15, fontweight='bold', color=INK)
fig2.text(0.02, 0.9, 'Rain decides radar quality, clouds decide optical and Dynamic World. Radar is always acquired (2-3 passes per month); the problem in the monsoon is wet ground, not missing data.', fontsize=9, color=INK2)
for ax, (col, t, cm, fmt) in zip(axs, [('rain_mm', 'Rain (mm / month)', 'Blues', '{:.0f}'), ('clear_share', 'S2 clear share', 'Greens', '{:.2f}'),
                                       ('s1_n', 'S1 acquisitions / pixel', 'Purples', '{:.1f}'), ('dw_n', 'DW clear looks / pixel', 'Oranges', '{:.1f}')]):
    M = R.groupby(['district', 'month'])[col].median().unstack().reindex(columns=range(1, 13))
    ax.imshow(M.values, cmap=cm, aspect='auto', vmin=0, vmax={'rain_mm': 500, 'clear_share': 1, 's1_n': 4, 'dw_n': 8}[col])
    for i in range(M.shape[0]):
        for j in range(12):
            v = M.values[i, j]; ax.text(j, i, fmt.format(v), ha='center', va='center', fontsize=5.6,
                                        color='white' if v > {'rain_mm': 300, 'clear_share': 0.65, 's1_n': 2.8, 'dw_n': 5}[col] else INK2)
    ax.set_xticks(range(12)); ax.set_xticklabels([m[0] for m in MN], fontsize=7); ax.set_yticks(range(len(M)))
    ax.set_yticklabels(M.index if ax is axs[0] else [], fontsize=7); ax.tick_params(length=0)
    for s in ax.spines.values(): s.set_visible(False)
    ax.set_title(t, loc='left', fontsize=10, fontweight='bold', color=INK)

with PdfPages(f'{OUT}/Kerala_CloudFree_Months_S2_DW.pdf') as pdf:
    pdf.savefig(fig)
print(res)
