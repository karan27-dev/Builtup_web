"""Before/after confusion matrices for the 6 Ernakulam pilot villages, with the rules applied. Run with the GIS venv.
Before = Dynamic World rule alone (every candidate kept). After = DW rule + ML score, KEEP + HIGH kept (score >= 0.37).
Output: PDF_Reports/7_DW_Pilot/Ernakulam6_Before_After_ConfusionMatrix.pdf (+ .png)"""
import json, numpy as np, pandas as pd, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
P = '/Users/karan/Desktop/Kerala/district_run/ernakulam/dw_pilot'
OUT = '/Users/karan/Desktop/Kerala/district_run/ernakulam/PDF_Reports/7_DW_Pilot/Ernakulam6_Before_After_L1'
plt.rcParams.update({'font.family': 'Helvetica Neue', 'font.size': 9})
INK, INK2, MUTED, NAVY = '#0b0b0b', '#52514e', '#8a8984', '#0d366b'
s = pd.read_csv(f'{P}/model_zoo/oof_scores.csv')[['id', 'Logistic L1 (sparse)']].rename(columns={'Logistic L1 (sparse)': 'score'})
L = pd.read_csv(f'{P}/human_check/final_labels_all_416.csv').set_index('id')
s['label'] = s.id.map(L.final_label); s = s[s.label != 'UNSURE']; t = s.label.isin(['NEW', 'CLR']).values
o = np.sort(s.score.values)[::-1]; cs = np.cumsum(t[np.argsort(-s.score.values)])
thr_keep = float(o[int(np.searchsorted(cs, np.ceil(0.80 * t.sum())))])          # keeps 80 % of construction
thr_high = float(np.quantile(s.score, 0.75))                                       # top 25 %
th = dict(thr_keep=thr_keep, thr_high=thr_high)
def cm(p):
    tp, fp, fn, tn = int((p & t).sum()), int((p & ~t).sum()), int((~p & t).sum()), int((~p & ~t).sum())
    pr = tp / (tp + fp); rc = tp / (tp + fn); return tp, fp, fn, tn, pr, rc, 2 * pr * rc / (pr + rc), (tp + tn) / len(t)
B = cm(np.ones(len(t), bool)); A = cm((s.score >= th['thr_keep']).values); Hh = cm((s.score >= th['thr_high']).values); H_P = Hh[4]
fig = plt.figure(figsize=(8.27, 11.69))
fig.text(0.06, 0.955, 'Ernakulam, six plain villages: before and after the precision filter', fontsize=14, fontweight='bold', color=INK)
fig.text(0.06, 0.942, f'{len(t)} detected patches checked on Esri Wayback (Feb 2025 vs latest) and Sentinel-2\nKarukutty, Parakkadavu, Mookkannoor, Kizhakkambalam, Kunnukara, Edavanakkad',
         fontsize=8, color=INK2, va='top')
for j, (name, sub, r) in enumerate([('BEFORE', 'Dynamic World rule only', B), ('AFTER', 'DW rule + L1 logistic filter', A)]):
    ax = fig.add_axes([0.13 + j * 0.45, 0.64, 0.30, 0.22]); M = np.array([[r[0], r[2]], [r[1], r[3]]])
    ax.imshow(np.array([[1, 0.35], [0.35, 0.12]]), cmap='Blues', vmin=0, vmax=1.2)
    for a in range(2):
        for b in range(2): ax.text(b, a, f"{['TP', 'FN', 'FP', 'TN'][a * 2 + b]}\n{M[a, b]}", ha='center', va='center', fontsize=14, fontweight='bold', color='white' if (a, b) == (0, 0) else INK)
    ax.set_xticks([0, 1]); ax.set_xticklabels(['predicted\nnew', 'predicted\nnot new'], fontsize=8.5)
    ax.set_yticks([0, 1]); ax.set_yticklabels(['construction\n(on image)', 'no\nconstruction'], fontsize=8.5); ax.tick_params(length=0)
    ax.set_title(f'{name}\n{sub}', loc='left', fontsize=11, fontweight='bold', color=NAVY if j else INK, pad=8)
    fig.text(0.13 + j * 0.45, 0.60, '\n'.join(f'{a:<10}{b}' for a, b in (('Precision', f'{r[4]:.0%}'), ('Recall', f'{r[5]:.2f}'), ('F1', f'{r[6]:.2f}'), ('Accuracy', f'{r[7]:.2f}'))),
             fontsize=9.5, family='Menlo', color=INK, va='top')
fig.text(0.06, 0.52, f'Result: false positives fall from {B[1]} to {A[1]} (-{1 - A[1] / B[1]:.0%}) and precision rises from {B[4]:.0%} to {A[4]:.0%},\nwhile {A[0]} of {B[0]} construction patches are kept (recall {A[5]:.2f}).',
         fontsize=9, color=INK, fontweight='bold', va='top')
fig.text(0.06, 0.478, f'Before, every DW detection is a prediction, so FN and TN are 0. HIGH list (top 25%): {Hh[0]+Hh[1]} patches, TP {Hh[0]}, FP {Hh[1]}, precision {Hh[4]:.0%}, recall {Hh[5]:.2f}.', fontsize=7.4, color=INK2)
fig.text(0.06, 0.455, 'What we applied', fontsize=11, fontweight='bold', color=INK)
rows = [('Step 1  Dynamic World rule (BEFORE)', None),
        ('Months', 'Jan, Feb, Mar of 2025 and of 2026 (cloud-free months); monthly mean of DW P(built), then the median of the 3 months'),
        ('Not built in 2025', 'P(built) median Jan-Mar 2025 < 0.30'),
        ('Large rise', 'P(built) 2026 - 2025 ≥ +0.15 (after removing the village-wide median change)'),
        ('February check', 'P(built) Feb 2026 - Feb 2025 ≥ +0.15'),
        ('Lasting change', 'same-month rise ≥ 0.15 in at least 2 of Jan / Feb / Mar 2026'),
        ('Trees replaced', 'P(trees) falls from 2025 to 2026'),
        ('Size', 'connected patch ≥ 4 pixels (≥ 400 m²)'),
        ('Step 2  ML filter (AFTER)', None),
        ('Model', 'L1 (sparse) logistic regression, best of 14 models tested; each village scored by a model trained on the other five'),
        ('Inputs', 'DW probabilities (built, bare, trees, crops) · Sentinel-2 brightness, NDBI, BSI, NDVI · Sentinel-1 radar VV, VH · patch size'),
        ('Decision', f"score ≥ {th['thr_keep']:.2f} kept as lead (keeps 80% of construction); top 25% (score ≥ {th['thr_high']:.2f}) = HIGH, precision {H_P:.0%}; lower = DROP"),
        ('Ground truth', None),
        ('Labels', 'construction = new building or cleared building site; no construction = trees cut, crop, or no visible change'),
        ('Who', '100 Parakkadavu patches labelled by a person, 312 by Claude, blind to the score; 4 unsure patches left out')]
y = 0.432
for k, v in rows:
    if v is None:
        y -= 0.006; fig.text(0.06, y, k, fontsize=9, fontweight='bold', color=NAVY); y -= 0.02; continue
    fig.text(0.08, y, k, fontsize=8, fontweight='bold', color=INK2); fig.text(0.25, y, v, fontsize=7.8, color=INK); y -= 0.019
fig.text(0.06, 0.04, 'Data: Google Dynamic World V1, Copernicus Sentinel-1/-2, Esri World Imagery Wayback. Kerala New Built-up Detection, Dec 2026.', fontsize=6.3, color=MUTED)
fig.savefig(OUT + '.png', dpi=200); fig.savefig(OUT + '.pdf'); print(B, A)
