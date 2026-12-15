"""One-page accuracy summary for the DW-only pilot, 6 plain villages of Ernakulam. Run with the GIS venv.
Inputs: human_check/final_labels_all_416.csv (human labels for Parakkadavu, Claude labels for the rest),
        eval/blocks_labelled.csv (162 random 100 m blocks for recall / TN / FN).
Output: PDF_Reports/7_DW_Pilot/DW_Pilot_Accuracy_OnePage.pdf (+ .png)"""
import pandas as pd, numpy as np, matplotlib, json
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
ROOT = '/Users/karan/Desktop/Kerala/district_run/ernakulam'; P = f'{ROOT}/dw_pilot'; OUT = f'{ROOT}/PDF_Reports/7_DW_Pilot/DW_Pilot_Accuracy_OnePage'
plt.rcParams.update({'font.family': 'Helvetica Neue', 'font.size': 8.5, 'axes.edgecolor': '#52514e'})
INK, INK2, MUTED, BLUE, NAVY, RED, ORANGE = '#0b0b0b', '#52514e', '#8a8984', '#256abf', '#0d366b', '#d62728', '#f28e2b'
L = pd.read_csv(f'{P}/human_check/final_labels_all_416.csv')
J = L[L.final_label != 'UNSURE'].copy(); J['pos'] = J.final_label.isin(['NEW', 'CLR'])
B = pd.read_csv(f'{P}/eval/blocks_labelled.csv')
H = json.load(open(f'{P}/human_check/app/human_labels.json'))
VIL = ['Karukutty', 'Parakkadavu', 'Mookkannoor', 'Kizhakkambalam', 'Kunnukara', 'Edavanakkad']
TAL = dict(Karukutty='Aluva', Parakkadavu='Aluva', Mookkannoor='Aluva', Kizhakkambalam='Kunnathunad', Kunnukara='Paravur', Edavanakkad='Kochi')
fig = plt.figure(figsize=(8.27, 11.69))   # A4 portrait
fig.text(0.05, 0.965, 'Dynamic World-only detection of new built-up: accuracy in six plain villages', fontsize=13.5, fontweight='bold', color=INK)
fig.text(0.05, 0.948, 'Ernakulam district, Kerala  ·  Jan-Mar 2025 vs Jan-Mar 2026  ·  every detected patch checked on Esri Wayback (Feb 2025 vs latest) and Sentinel-2', fontsize=8, color=INK2)
# KPI row
tp, fp = int(J.pos.sum()), int((~J.pos).sum()); prec = tp / len(J)
t = B.truth.isin(['NEW', 'CLR']); p_ = B.pred == 1
btp, bfp, bfn, btn = int((t & p_).sum()), int((~t & p_).sum()), int((t & ~p_).sum()), int((~t & ~p_).sum())
bp, br = btp / (btp + bfp), btp / (btp + bfn); bf1 = 2 * bp * br / (bp + br)
newp = (J.final_label == 'NEW').mean()
kp = [(f'{len(L)}', 'patches detected\n' + f'{L.area_m2.sum() / 1e4:.1f} ha'), (f'{prec:.0%}', 'precision\nconstruction (new + cleared)'),
      (f'{newp:.0%}', 'precision\nfinished new building'), (f'{br:.2f}', 'recall\n(random blocks)'), (f'{bf1:.2f}', 'F1\n(random blocks)')]
for i, (v, l) in enumerate(kp):
    x = 0.05 + i * 0.182
    fig.patches.append(Rectangle((x, 0.865), 0.17, 0.068, transform=fig.transFigure, fc='#f3f6fb', ec='none'))
    fig.text(x + 0.012, 0.905, v, fontsize=17, fontweight='bold', color=NAVY); fig.text(x + 0.012, 0.872, l, fontsize=7, color=INK2, linespacing=1.25)
# A: per-village table
fig.text(0.05, 0.842, 'A  Results by village (each detected patch labelled)', fontsize=10, fontweight='bold', color=INK)
cols = ['Village', 'Taluk', 'Patches', 'Area ha', 'New bldg', 'Cleared', 'Trees/crop', 'No change', 'Unsure', 'TP', 'FP', 'Precision']
xs = [0.05, 0.19, 0.29, 0.36, 0.43, 0.51, 0.58, 0.66, 0.74, 0.80, 0.85, 0.90]
y = 0.822
for c, x in zip(cols, xs): fig.text(x, y, c, fontsize=7.3, fontweight='bold', color=INK2, ha='left' if c in ('Village', 'Taluk') else 'left')
fig.add_artist(plt.Line2D([0.05, 0.96], [y - 0.005, y - 0.005], color='#c9c8c3', lw=0.6, transform=fig.transFigure))
def row(name, d, bold=False):
    global y
    y -= 0.019; jj = d[d.final_label != 'UNSURE']; tpv = int(jj.final_label.isin(['NEW', 'CLR']).sum()); fpv = len(jj) - tpv
    vals = [name, TAL.get(name.rstrip(' *'), ''), len(d), f'{d.area_m2.sum() / 1e4:.1f}', (d.final_label == 'NEW').sum(), (d.final_label == 'CLR').sum(), (d.final_label == 'VEG').sum(),
            (d.final_label == 'NC').sum(), (d.final_label == 'UNSURE').sum(), tpv, fpv, f'{tpv / len(jj):.0%}' if len(jj) else '-']
    for v, x in zip(vals, xs): fig.text(x, y, str(v), fontsize=7.8, color=INK, fontweight='bold' if bold else 'normal')
for v in VIL: row(v + (' *' if v == 'Parakkadavu' else ''), L[L.village == v])
fig.add_artist(plt.Line2D([0.05, 0.96], [y - 0.006, y - 0.006], color='#c9c8c3', lw=0.6, transform=fig.transFigure))
row('All six', L, bold=True)
fig.text(0.05, y - 0.02, 'TP = patch is construction (new building or cleared building site); FP = trees cut / crop / no visible change.  * Parakkadavu labelled by a person, the other five by Claude.',
         fontsize=6.6, color=MUTED)
# B: confusion matrix (blocks)
ax = fig.add_axes([0.15, 0.43, 0.25, 0.18])
M = np.array([[btp, bfn], [bfp, btn]])
ax.imshow(np.array([[1, 0.35], [0.35, 0.12]]), cmap='Blues', vmin=0, vmax=1.2)
for i in range(2):
    for j in range(2):
        ax.text(j, i, f"{['TP', 'FN', 'FP', 'TN'][i * 2 + j]}\n{M[i, j]}", ha='center', va='center', fontsize=12, fontweight='bold', color='white' if (i, j) == (0, 0) else INK)
ax.set_xticks([0, 1]); ax.set_xticklabels(['detected', 'not detected']); ax.set_yticks([0, 1]); ax.set_yticklabels(['construction\n(on image)', 'no construction\n(on image)'])
ax.tick_params(length=0)
fig.text(0.05, 0.64, 'B  Confusion matrix: 162 random 100 m blocks', fontsize=10, fontweight='bold', color=INK)
fig.text(0.05, 0.627, '18 random 300 m cells (3 per village); every block labelled on Wayback before looking at the detections', fontsize=6.8, color=MUTED)
fig.text(0.46, 0.555, '\n'.join([f'Precision   TP/(TP+FP)   = {btp}/{btp + bfp} = {bp:.2f}', f'Recall      TP/(TP+FN)   = {btp}/{btp + bfn} = {br:.2f}',
                                    f'F1          2PR/(P+R)    = {bf1:.2f}', f'Accuracy    (TP+TN)/all  = {(btp + btn) / len(B):.2f}']), fontsize=8.3, family='Menlo', color=INK, va='center')
fig.text(0.46, 0.475, 'Accuracy looks high only because most blocks have no change;\nprecision and recall are the numbers to quote.', fontsize=7, color=INK2)
# C: precision by tier and size
fig.text(0.05, 0.395, 'C  Where the detections are reliable (all 416 patches)', fontsize=10, fontweight='bold', color=INK)
ax = fig.add_axes([0.17, 0.245, 0.32, 0.13])
grp = [('High tier', J.tier == 'High'), ('Medium tier', J.tier == 'Medium'), ('Low tier', J.tier == 'Low'),
       ('≥ 3,000 m²', J.area_m2 >= 3000), ('1,000-3,000 m²', (J.area_m2 >= 1000) & (J.area_m2 < 3000)), ('< 1,000 m²', J.area_m2 < 1000)]
vals = [J[m].pos.mean() for _, m in grp]; ns = [int(m.sum()) for _, m in grp]
ax.barh(range(6)[::-1], vals, color=[RED, ORANGE, '#c9c8c3', NAVY, BLUE, '#9ec5f4'], height=0.65)
for i, (v, n) in enumerate(zip(vals, ns)): ax.text(v + 0.01, 5 - i, f'{v:.0%}  (n={n})', va='center', fontsize=7.5)
ax.set_yticks(range(6)[::-1]); ax.set_yticklabels([g for g, _ in grp], fontsize=7.8); ax.set_xlim(0, 1.05); ax.set_xticks([0, .25, .5, .75, 1]); ax.set_xticklabels(['0', '25%', '50%', '75%', '100%'])
ax.spines[['top', 'right']].set_visible(False); ax.set_xlabel('precision (construction)', fontsize=7.5, labelpad=1)
hb = J[(J.tier == 'High') | (J.area_m2 >= 3000)]
fig.text(0.52, 0.35, 'Use for targeting', fontsize=9, fontweight='bold', color=INK)
fig.text(0.52, 0.255, '\n'.join([f'High tier OR area ≥ 3,000 m²:', f'  {len(hb)} patches, precision {hb.pos.mean():.0%},', f'  holds {int(hb.pos.sum())} of {int(J.pos.sum())} construction patches ({hb.pos.sum() / J.pos.sum():.0%}).',
                                 '', 'High tier = built rise ≥ 0.25 and', 'Feb-Feb rise ≥ 0.25.', 'Small patches (< 1,000 m²) are mostly', 'tree cutting or noise.']), fontsize=7.8, color=INK2, va='bottom')
# D: label check + method
fig.text(0.05, 0.19, 'D  Method and label quality', fontsize=10, fontweight='bold', color=INK)
ids = [k for k in H]; Lp = L.set_index('id')
g = lambda x: x in ('NEW', 'CLR')
agree = sum(g(H[k]['label']) == g(Lp.loc[k, 'claude_label']) for k in ids if H[k]['label'] != 'UNSURE')
txt = ['Rule (Dynamic World built probability, 10 m): median Jan-Mar 2025 < 0.30; median Jan-Mar 2026 rises ≥ 0.15; Feb 2026 - Feb 2025 ≥ 0.15;',
       'rise holds in ≥ 2 of Jan/Feb/Mar 2026; tree probability falls; patch ≥ 4 pixels (400 m²). No radar, no trained model.',
       f'Labels: a person labelled all 100 Parakkadavu patches; Claude labelled the other 316. On Parakkadavu, Claude agreed with the person on',
       f'"construction or not" for {agree} of {len([k for k in ids if H[k]["label"] != "UNSURE"])} patches; Claude labels may be about ±10 points off the human figure.',
       'Imagery: Wayback 2025 = 7-9 Feb 2025 for all; Wayback 2026 = Dec 2025 - Apr 2026 (18% in Jan-Feb 2026). Changes after April 2026 are not visible.',
       'Main error: tree cutting and replanting, which Dynamic World reads as built-up. Recall is from 10 changed blocks only (wide error bar).']
for i, s in enumerate(txt): fig.text(0.05, 0.17 - i * 0.016, s, fontsize=7, color=INK2)
fig.text(0.05, 0.035, 'Data: Google Dynamic World V1, Copernicus Sentinel-2 (Cloud Score+), Esri World Imagery Wayback; census village boundaries. Kerala New Built-up Detection, Dec 2026.',
         fontsize=6.3, color=MUTED)
fig.savefig(OUT + '.png', dpi=200); fig.savefig(OUT + '.pdf')
print('ok', prec, newp, len(hb), hb.pos.mean())
