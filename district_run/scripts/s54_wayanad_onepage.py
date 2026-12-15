"""Wayanad one-page evaluation from a stratified random sample (27 HIGH, 18 KEEP, 18 DROP) labelled blind by Claude
on Sentinel-2 Jan-Mar 2025 vs 2026 (no Wayback after 2025). Stratum positive rates are scaled to all 636 patches.
Run with the GIS venv. Output: PDF_Reports/7_DW_Pilot/Wayanad_Pipeline_Accuracy_OnePage.pdf"""
import pandas as pd, numpy as np, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
W = '/Users/karan/Desktop/Kerala/district_run/ernakulam/dw_pilot/wayanad'
OUT = '/Users/karan/Desktop/Kerala/district_run/ernakulam/PDF_Reports/7_DW_Pilot/Wayanad_Pipeline_Accuracy_OnePage'
plt.rcParams.update({'font.family': 'Helvetica Neue', 'font.size': 8.5})
INK, INK2, MUTED, NAVY, RED = '#0b0b0b', '#52514e', '#8a8984', '#0d366b', '#d62728'
s = pd.read_csv(f'{W}/scores.csv'); d = pd.read_csv(f'{W}/claude_labels.csv').merge(s, on='id')
J = d[d.claude_label != 'UNSURE'].copy(); J['t'] = J.claude_label == 'POS'
N = s.pipeline.value_counts(); G = ['HIGH', 'KEEP', 'DROP']
rate = {g: J[J.pipeline == g].t.mean() for g in G}; est = {g: rate[g] * N[g] for g in G}; tot = sum(est.values())
def m(kept, tp):
    fp, fn = kept - tp, tot - tp; tn = N.sum() - kept - fn; P_, R_ = tp / kept, tp / tot
    return dict(kept=int(kept), TP=tp, FP=fp, FN=fn, TN=tn, P=P_, R=R_, F1=2 * P_ * R_ / (P_ + R_), A=(tp + tn) / N.sum())
R = {'DW rule only': m(N.sum(), tot), 'Pipeline KEEP + HIGH': m(N['HIGH'] + N['KEEP'], est['HIGH'] + est['KEEP']), 'Pipeline HIGH only': m(N['HIGH'], est['HIGH'])}
fig = plt.figure(figsize=(8.27, 11.69))
fig.text(0.05, 0.965, 'Pipeline on five hilly villages of Wayanad: accuracy one-pager', fontsize=14, fontweight='bold', color=INK)
fig.text(0.05, 0.948, f'{N.sum()} DW candidates · estimate from a blind random sample of {len(d)} patches (27 HIGH, 18 KEEP, 18 DROP), checked on Sentinel-2 only', fontsize=7.8, color=INK2)
fig.patches.append(Rectangle((0.05, 0.895), 0.90, 0.038, transform=fig.transFigure, fc='#fdecea', ec='none'))
fig.text(0.06, 0.909, 'Lower confidence than the Ernakulam pages: Esri Wayback has no image after 2025 here, so labels are from 10 m Sentinel-2 only,\nand the model was trained on plain Ernakulam villages.', fontsize=7.8, color=RED, va='center')
k, h, dd = R['Pipeline KEEP + HIGH'], R['Pipeline HIGH only'], R['DW rule only']
kp = [(f"{dd['P']:.0%} to {h['P']:.0%}", 'precision\nDW only to HIGH'), (f"{k['P']:.0%}", 'precision\nKEEP + HIGH'), (f"{dd['FP']:.0f} to {h['FP']:.0f}", 'false positives (est.)\nDW only to HIGH'),
      (f"{h['R']:.2f}", 'recall\nHIGH'), (f"{h['F1']:.2f}", 'F1\nHIGH')]
for i, (v, l) in enumerate(kp):
    x = 0.05 + i * 0.182
    fig.patches.append(Rectangle((x, 0.81), 0.17, 0.068, transform=fig.transFigure, fc='#f3f6fb', ec='none'))
    fig.text(x + 0.012, 0.85, v, fontsize=15, fontweight='bold', color=NAVY); fig.text(x + 0.012, 0.817, l, fontsize=7, color=INK2, linespacing=1.25)
fig.text(0.05, 0.785, 'A  Sample checked (counts)', fontsize=10, fontweight='bold', color=INK)
cols = ['Pipeline group', 'Patches (all)', 'Sampled', 'Change seen', 'No change', 'Unsure', 'Share with change']; xs = [0.05, 0.22, 0.35, 0.46, 0.58, 0.69, 0.79]
y = 0.765
for c, x in zip(cols, xs): fig.text(x, y, c, fontsize=7.8, fontweight='bold', color=INK2)
fig.add_artist(plt.Line2D([0.05, 0.96], [y - 0.006, y - 0.006], color='#c9c8c3', lw=0.6, transform=fig.transFigure))
for g in G:
    x_ = d[d.pipeline == g]; y -= 0.02
    for v, x in zip([g, N[g], len(x_), (x_.claude_label == 'POS').sum(), (x_.claude_label == 'NC').sum(), (x_.claude_label == 'UNSURE').sum(), f'{rate[g]:.0%}'], xs): fig.text(x, v if False else y, str(v), fontsize=8.3, color=INK)
fig.text(0.05, 0.665, 'B  Estimated metrics for all 636 patches (sample rates scaled to each group)', fontsize=10, fontweight='bold', color=INK)
cols = ['Method', 'Kept', 'TP', 'FP', 'FN', 'TN', 'Precision', 'Recall', 'F1', 'Accuracy']; xs = [0.05, 0.30, 0.37, 0.43, 0.49, 0.55, 0.62, 0.72, 0.80, 0.87]
y = 0.645
for c, x in zip(cols, xs): fig.text(x, y, c, fontsize=7.8, fontweight='bold', color=INK2)
fig.add_artist(plt.Line2D([0.05, 0.96], [y - 0.006, y - 0.006], color='#c9c8c3', lw=0.6, transform=fig.transFigure))
for name, r in R.items():
    y -= 0.022
    for v, x in zip([name, r['kept'], f"{r['TP']:.0f}", f"{r['FP']:.0f}", f"{r['FN']:.0f}", f"{r['TN']:.0f}", f"{r['P']:.0%}", f"{r['R']:.2f}", f"{r['F1']:.2f}", f"{r['A']:.2f}"], xs):
        fig.text(x, y, str(v), fontsize=8.3, color=INK, fontweight='bold' if name == 'Pipeline HIGH only' else 'normal')
for j, name in enumerate(['Pipeline KEEP + HIGH', 'Pipeline HIGH only']):
    r = R[name]; ax = fig.add_axes([0.10 + j * 0.45, 0.33, 0.25, 0.18]); Mx = np.array([[r['TP'], r['FN']], [r['FP'], r['TN']]])
    ax.imshow(np.array([[1, 0.35], [0.35, 0.12]]), cmap='Blues', vmin=0, vmax=1.2)
    for a in range(2):
        for b in range(2): ax.text(b, a, f"{['TP', 'FN', 'FP', 'TN'][a * 2 + b]}\n≈{Mx[a, b]:.0f}", ha='center', va='center', fontsize=12, fontweight='bold', color='white' if (a, b) == (0, 0) else INK)
    ax.set_xticks([0, 1]); ax.set_xticklabels(['kept', 'dropped'], fontsize=8); ax.set_yticks([0, 1]); ax.set_yticklabels(['change', 'no\nchange'], fontsize=8); ax.tick_params(length=0)
    ax.set_title(f"{'C' if j == 0 else 'D'}  {name} (estimated)", loc='left', fontsize=10, fontweight='bold', pad=8)
    fig.text(0.10 + j * 0.45, 0.30, f"Precision {r['P']:.0%} · Recall {r['R']:.2f} · F1 {r['F1']:.2f} · Accuracy {r['A']:.2f}", fontsize=7.8, color=INK2)
fig.text(0.05, 0.255, 'E  Reading the result', fontsize=10, fontweight='bold', color=INK)
lines = [f"Only about 1 in 4 DW candidates shows a visible change in Wayanad ({dd['P']:.0%}), against 35-42% in plain Ernakulam.",
         f"The model still ranks well: HIGH patches show change {rate['HIGH']:.0%} of the time, KEEP {rate['KEEP']:.0%}, DROP {rate['DROP']:.0%}.",
         f"But it keeps too much: {N['HIGH']} of {N.sum()} patches are HIGH (51%, vs 18-30% in Ernakulam), so precision is lower ({h['P']:.0%}).",
         'Why: the model learnt on plain villages; Wayanad patches have little built-up around them (2 km context 0.09 vs 0.28),',
         'which the model reads as a sign of new building; hilly plantations, tea/coffee and tree cutting add false alarms.',
         '', 'Next: (1) human check of the top HIGH patches on Google satellite; (2) retrain with Wayanad labels or raise the HIGH cut-off',
         '(top 15-20% instead of 30%) for hilly villages; (3) use November 2026 Sentinel-2 / Google imagery as the "after" picture.']
for i, t_ in enumerate(lines): fig.text(0.05, 0.235 - i * 0.017, t_, fontsize=7.6, color=INK2)
fig.text(0.05, 0.085, 'Method: DW rule (median P(built) Jan-Mar 2025 < 0.30, rise ≥ 0.15, Feb rise ≥ 0.15, holds 2 of 3 months, trees fall, ≥ 400 m²) then the', fontsize=7, color=INK2)
fig.text(0.05, 0.07, 'Ernakulam logistic model (DW + Sentinel-2 + Sentinel-1). "Change" = new bright roof or bare soil in ≥ 2 of Jan-Mar 2026 that was absent in 2025.', fontsize=7, color=INK2)
fig.text(0.05, 0.055, f'Limits: one labeller, 10 m imagery, {len(J)} judged sample patches (error bars about ±10-15 points); TP/FP/FN/TN are scaled estimates.', fontsize=7, color=INK2)
fig.text(0.05, 0.025, 'Data: Google Dynamic World V1, Copernicus Sentinel-1/-2, Esri World Imagery Wayback. Kerala New Built-up Detection, Dec 2026.', fontsize=6.3, color=MUTED)
fig.savefig(OUT + '.png', dpi=200); fig.savefig(OUT + '.pdf')
print({k_: {kk: round(float(vv), 2) for kk, vv in v.items()} for k_, v in R.items()})
