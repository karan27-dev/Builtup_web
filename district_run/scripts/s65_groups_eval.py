"""G1-G4 evaluation (6 Ernakulam villages each): stratified blind sample (24 HIGH, 15 KEEP, 12 DROP) labelled by Claude on
Wayback + Sentinel-2; sample rates scaled to all patches with weights N_group / n_group. Methods: DW only, L1 KEEP+HIGH (>=0.405),
L1 HIGH (>=0.654), L1 TOP (>=0.80). GIS venv. Output: groups/groups_metrics.csv and PDF_Reports/7_DW_Pilot/Groups_G1-G4_Accuracy.pdf"""
import os, numpy as np, pandas as pd, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
P = '/Users/karan/Desktop/Kerala/district_run/ernakulam/dw_pilot/groups'; OUT = '/Users/karan/Desktop/Kerala/district_run/ernakulam/PDF_Reports/7_DW_Pilot/Groups_G1-G4_Accuracy'
VIL = {'G1': 'Kuzhuppilly, Chellanam, Keecherry, Kodanad, Vengoor West, Thrikkariyoor', 'G2': 'Thrikkakara N., Rayamangalam, Irapuram, Vengoor, Vadavukode, Asamannoor',
       'G3': 'Thiruvaniyoor, Pindimana, Valakam, Pothanikkad, Varappetty, Aikaranad N.', 'G4': 'Pattimattom, Keerampara, Arakapady, Mulavoor, Kombanad, Ramamangalam'}
M = [('DW rule only', -1), ('L1 KEEP + HIGH', 0.405), ('L1 HIGH', 0.654), ('L1 TOP (new cut-off)', 0.80)]
rows = []; allw = []
for G in ('G1', 'G2', 'G3', 'G4'):
    if not os.path.exists(f'{P}/{G}/claude_labels.csv') or len(pd.read_csv(f'{P}/{G}/claude_labels.csv')) == 0: continue
    s = pd.read_csv(f'{P}/{G}/scores_L1.csv'); N = s.pipeline.value_counts()
    d = pd.read_csv(f'{P}/{G}/claude_labels.csv').merge(s, on='id'); n = d.pipeline.value_counts()
    d = d[d.claude_label != 'UNSURE'].copy(); d['w'] = d.pipeline.map(lambda g: N[g] / n[g]); d['t'] = d.claude_label.isin(['NEW', 'CLR']); d['G'] = G; allw.append(d)
    for name, thr in M:
        p = d.score >= thr; t = d.t; w = d.w
        tp, fp, fn, tn = (w * (p & t)).sum(), (w * (p & ~t)).sum(), (w * (~p & t)).sum(), (w * (~p & ~t)).sum()
        rows.append(dict(group=G, villages=VIL[G], patches=len(s), method=name, kept=round(tp + fp), TP=round(tp), FP=round(fp), FN=round(fn), TN=round(tn),
                         precision=tp / (tp + fp), recall=tp / (tp + fn), F1=2 * tp / (2 * tp + fp + fn), accuracy=(tp + tn) / w.sum(), sample=len(d)))
d = pd.concat(allw)
for name, thr in M:
    p = d.score >= thr; t = d.t; w = d.w
    tp, fp, fn, tn = (w * (p & t)).sum(), (w * (p & ~t)).sum(), (w * (~p & t)).sum(), (w * (~p & ~t)).sum()
    rows.append(dict(group='ALL', villages='all groups', patches=None, method=name, kept=round(tp + fp), TP=round(tp), FP=round(fp), FN=round(fn), TN=round(tn),
                     precision=tp / (tp + fp), recall=tp / (tp + fn), F1=2 * tp / (2 * tp + fp + fn), accuracy=(tp + tn) / w.sum(), sample=len(d)))
R = pd.DataFrame(rows); R.to_csv(f'{P}/groups_metrics.csv', index=False)
print(R[['group', 'method', 'kept', 'TP', 'FP', 'FN', 'TN', 'precision', 'recall', 'F1', 'accuracy']].round(2).to_string(index=False))
# ---- page
plt.rcParams.update({'font.family': 'Helvetica Neue', 'font.size': 8.5}); INK, INK2, MUTED, NAVY = '#0b0b0b', '#52514e', '#8a8984', '#0d366b'
fig = plt.figure(figsize=(8.27, 11.69)); groups = [g for g in ('G1', 'G2', 'G3', 'G4') if g in set(R.group)]
fig.text(0.05, 0.965, f'Pipeline on {len(groups)} more groups of 6 Ernakulam villages ({6*len(groups)} villages): accuracy', fontsize=14, fontweight='bold', color=INK)
fig.text(0.05, 0.948, f'{int(R[R.group.isin(groups)].drop_duplicates("group").patches.sum())} DW candidate patches · blind random sample per group (24 HIGH, 15 KEEP, 12 DROP), '
         'labelled on Wayback + Sentinel-2; counts scaled to all patches', fontsize=7.6, color=INK2)
A = R[R.group == 'ALL'].set_index('method')
kp = [(f"{A.loc['DW rule only', 'precision']:.0%}", 'precision\nDW rule only'), (f"{A.loc['L1 KEEP + HIGH', 'precision']:.0%}", 'precision\nL1 KEEP + HIGH'),
      (f"{A.loc['L1 HIGH', 'precision']:.0%}", 'precision\nL1 HIGH (≥ 0.65)'), (f"{A.loc['L1 TOP (new cut-off)', 'precision']:.0%}", 'precision\nL1 TOP (≥ 0.80)'),
      (f"{A.loc['L1 TOP (new cut-off)', 'recall']:.2f}", 'recall\nL1 TOP')]
for i, (v, l) in enumerate(kp):
    x = 0.05 + i * 0.182; fig.patches.append(Rectangle((x, 0.865), 0.17, 0.068, transform=fig.transFigure, fc='#e4eefb' if i == 3 else '#f3f6fb', ec='none'))
    fig.text(x + 0.012, 0.905, v, fontsize=16, fontweight='bold', color=NAVY); fig.text(x + 0.012, 0.872, l, fontsize=7, color=INK2, linespacing=1.25)
cols = ['Group / method', 'Kept', 'TP', 'FP', 'FN', 'TN', 'Precision', 'Recall', 'F1', 'Accuracy']; xs = [0.05, 0.33, 0.40, 0.46, 0.52, 0.58, 0.65, 0.75, 0.83, 0.89]
y = 0.84
for c, x in zip(cols, xs): fig.text(x, y, c, fontsize=7.8, fontweight='bold', color=INK2)
for G in groups + ['ALL']:
    y -= 0.008; fig.add_artist(plt.Line2D([0.05, 0.96], [y, y], color='#c9c8c3', lw=0.6, transform=fig.transFigure)); y -= 0.018
    fig.text(0.05, y, ('All groups (weighted)' if G == 'ALL' else f'{G}: {VIL[G]}'), fontsize=7.6, fontweight='bold', color=NAVY)
    for _, r in R[R.group == G].iterrows():
        y -= 0.0165; bold = r.method.startswith('L1 TOP')
        for v, x in zip(['   ' + r.method, r.kept, r.TP, r.FP, r.FN, r.TN, f'{r.precision:.0%}', f'{r.recall:.2f}', f'{r.F1:.2f}', f'{r.accuracy:.2f}'], xs):
            fig.text(x, y, str(v), fontsize=7.6, color=INK, fontweight='bold' if bold else 'normal')
y -= 0.03
txt = ['What we did', '1  Dynamic World rule on each village (P(built) Jan-Mar 2025 < 0.30, rise ≥ 0.15, Feb rise ≥ 0.15, holds 2 of 3 months, trees fall, ≥ 400 m²).',
       '2  L1 logistic model (trained on 556 labelled plain patches, no labels from these groups) scores every patch 0-1.',
       '3  Claude checked a blind random sample in each group on Esri Wayback + Sentinel-2; results scaled to all patches.', '',
       'What we found', '• At the old HIGH cut-off (0.65) precision is 57-67% in G2-G4 (88% in G1), lower than in the pilot (80%): most villages are',
       '  rolling terrain (slope 5-7°), where plantation clearing and replanting look like new built-up to Dynamic World.',
       '• Raising the cut-off to score ≥ 0.80 (TOP) gives 78-100% per group (83% overall); the same cut-off gives 81-82% in the',
       '  earlier 6 + 5 plain villages, so it is not tuned only to this sample. The price is recall (~0.3-0.7, 0.48 overall).',
       '• Recommended use: TOP = firm leads; HIGH below 0.80 = leads after a quick visual check; KEEP = optional; DROP = ignore.', '',
       'Limits: labels by Claude on images (Parakkadavu check: 77% agreement with a person); ~48 judged patches per group, so each',
       'group figure has about ±10-12 points of error; the TOP cut-off was confirmed on two other label sets but should be re-checked by a person.']
for t_ in txt:
    head = t_ in ('What we did', 'What we found')
    fig.text(0.05, y, t_, fontsize=9.5 if head else 7.5, fontweight='bold' if head else 'normal', color=INK if head else INK2); y -= 0.02 if head else 0.0155
fig.text(0.05, 0.02, 'Data: Google Dynamic World V1, Copernicus Sentinel-1/-2, Esri World Imagery Wayback. Kerala New Built-up Detection, Dec 2026.', fontsize=6.3, color=MUTED)
fig.savefig(OUT + '.png', dpi=200); fig.savefig(OUT + '.pdf')
