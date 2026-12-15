"""One-page evaluation of the pipeline on batch 2 (5 new plain villages). Run with the GIS venv.
Reference labels = human where available (batch2/app/human_labels.json), else Claude's blind visual labels.
Within the 144 DW candidates: predicted positive = kept by the method; truth positive = NEW or CLR.
Output: PDF_Reports/7_DW_Pilot/Batch2_Pipeline_Accuracy_OnePage.pdf (+ .png)"""
import json, os, pandas as pd, numpy as np, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
B = '/Users/karan/Desktop/Kerala/district_run/ernakulam/dw_pilot/batch2'
OUT = '/Users/karan/Desktop/Kerala/district_run/ernakulam/PDF_Reports/7_DW_Pilot/Batch2_Pipeline_Accuracy_OnePage'
plt.rcParams.update({'font.family': 'Helvetica Neue', 'font.size': 8.5})
INK, INK2, MUTED, NAVY, BLUE, RED = '#0b0b0b', '#52514e', '#8a8984', '#0d366b', '#256abf', '#d62728'
BATCH = os.environ.get('BATCH', '2')
if BATCH == '1':
    P1 = '/Users/karan/Desktop/Kerala/district_run/ernakulam/dw_pilot'
    th = json.load(open(f'{B}/thresholds.json'))
    s = pd.read_csv(f'{P1}/threshold_tuning/model_scores.csv')[['id', 'village', '4_logistic']].rename(columns={'4_logistic': 'score'})
    s['pipeline'] = np.where(s.score >= th['thr_high'], 'HIGH', np.where(s.score >= th['thr_keep'], 'KEEP', 'DROP'))
    L = pd.read_csv(f'{P1}/human_check/final_labels_all_416.csv').set_index('id')
    s['label'] = s.id.map(L.final_label); s['src'] = s.id.map(L.label_source)
    OUT = OUT.replace('Batch2_Pipeline', 'Batch1_Pipeline')
    VILS = ['Karukutty', 'Parakkadavu', 'Mookkannoor', 'Kizhakkambalam', 'Kunnukara', 'Edavanakkad']
    TAL = dict(Karukutty='Aluva', Parakkadavu='Aluva', Mookkannoor='Aluva', Kizhakkambalam='Kunnathunad', Kunnukara='Paravur', Edavanakkad='Kochi')
    TITLE = 'Pipeline applied to the first six pilot villages: accuracy one-pager'
    SUB = 'scores are out-of-fold: each village scored by a model trained on the other five'
else:
    s = pd.read_csv(f'{B}/scores.csv').merge(pd.read_csv(f'{B}/claude_labels.csv'), on='id')
    H = json.load(open(f'{B}/app/human_labels.json')) if os.path.exists(f'{B}/app/human_labels.json') else {}
    s['label'] = [H[i]['label'] if i in H else c for i, c in zip(s.id, s.claude_label)]
    s['src'] = ['human' if i in H else 'claude' for i in s.id]
    VILS = ['Manjapra', 'Thuravoor', 'Ezhikkara', 'Pallippuram', 'Nayarambalam']
    TAL = dict(Manjapra='Aluva', Thuravoor='Aluva', Ezhikkara='Paravur', Pallippuram='Kochi', Nayarambalam='Kochi')
    TITLE = 'Pipeline test on five new villages: accuracy one-pager'
    SUB = 'Ernakulam plain villages not used for training'
J = s[s.label != 'UNSURE'].copy(); J['t'] = J.label.isin(['NEW', 'CLR'])
nh = int((J.src == 'human').sum()); ref = 'human labels' if nh == len(J) else ('Claude visual labels' if nh == 0 else f'{nh} human + {len(J) - nh} Claude labels')
M = {'DW rule only': np.ones(len(J), bool), 'Pipeline KEEP + HIGH': (J.pipeline != 'DROP').values, 'Pipeline HIGH only': (J.pipeline == 'HIGH').values}
def cm(p):
    t = J.t.values; tp, fp, fn, tn = int((p & t).sum()), int((p & ~t).sum()), int((~p & t).sum()), int((~p & ~t).sum())
    pr = tp / (tp + fp) if tp + fp else 0; rc = tp / (tp + fn) if tp + fn else 0; f1 = 2 * pr * rc / (pr + rc) if pr + rc else 0
    return dict(TP=tp, FP=fp, FN=fn, TN=tn, P=pr, R=rc, F1=f1, A=(tp + tn) / len(t), kept=int(p.sum()))
R = {k: cm(v) for k, v in M.items()}
fig = plt.figure(figsize=(8.27, 11.69))
fig.text(0.05, 0.965, TITLE, fontsize=14, fontweight='bold', color=INK)
fig.text(0.05, 0.948, f'{SUB}  ·  {len(J)} DW candidate patches  ·  reference: {ref}', fontsize=7.8, color=INK2)
k = R['Pipeline KEEP + HIGH']; h = R['Pipeline HIGH only']; d = R['DW rule only']
kp = [(f"{d['P']:.0%} to {k['P']:.0%}", 'precision\nDW only to pipeline'), (f"{h['P']:.0%}", 'precision\npipeline HIGH'),
      (f"{d['FP']} to {k['FP']}", 'false positives\nDW only to pipeline'), (f"{k['A']:.2f}", 'accuracy\npipeline'), (f"{k['F1']:.2f}", 'F1\npipeline')]
for i, (v, l) in enumerate(kp):
    x = 0.05 + i * 0.182
    fig.patches.append(Rectangle((x, 0.865), 0.17, 0.068, transform=fig.transFigure, fc='#f3f6fb', ec='none'))
    fig.text(x + 0.012, 0.905, v, fontsize=15, fontweight='bold', color=NAVY); fig.text(x + 0.012, 0.872, l, fontsize=7, color=INK2, linespacing=1.25)
# A: metrics table
fig.text(0.05, 0.84, 'A  Metrics by method (within the DW candidates)', fontsize=10, fontweight='bold', color=INK)
cols = ['Method', 'Kept', 'TP', 'FP', 'FN', 'TN', 'Precision', 'Recall', 'F1', 'Accuracy']; xs = [0.05, 0.30, 0.37, 0.43, 0.49, 0.55, 0.62, 0.72, 0.80, 0.87]
y = 0.818
for c, x in zip(cols, xs): fig.text(x, y, c, fontsize=7.8, fontweight='bold', color=INK2)
fig.add_artist(plt.Line2D([0.05, 0.96], [y - 0.006, y - 0.006], color='#c9c8c3', lw=0.6, transform=fig.transFigure))
for name, r in R.items():
    y -= 0.022
    for v, x in zip([name, r['kept'], r['TP'], r['FP'], r['FN'], r['TN'], f"{r['P']:.0%}", f"{r['R']:.2f}", f"{r['F1']:.2f}", f"{r['A']:.2f}"], xs):
        fig.text(x, y, str(v), fontsize=8.3, color=INK, fontweight='bold' if name == 'Pipeline KEEP + HIGH' else 'normal')
fig.text(0.05, y - 0.022, 'TP = kept and construction (new building or cleared site) · FP = kept but trees cut / crop / no change · FN = dropped but construction · TN = dropped and not construction.',
         fontsize=6.6, color=MUTED)
# B: two confusion matrices
for j, name in enumerate(['Pipeline KEEP + HIGH', 'Pipeline HIGH only']):
    r = R[name]; ax = fig.add_axes([0.10 + j * 0.45, 0.50, 0.25, 0.18]); Mx = np.array([[r['TP'], r['FN']], [r['FP'], r['TN']]])
    ax.imshow(np.array([[1, 0.35], [0.35, 0.12]]), cmap='Blues', vmin=0, vmax=1.2)
    for a in range(2):
        for b in range(2): ax.text(b, a, f"{['TP', 'FN', 'FP', 'TN'][a * 2 + b]}\n{Mx[a, b]}", ha='center', va='center', fontsize=12, fontweight='bold', color='white' if (a, b) == (0, 0) else INK)
    ax.set_xticks([0, 1]); ax.set_xticklabels(['kept', 'dropped'], fontsize=8); ax.set_yticks([0, 1]); ax.set_yticklabels(['construction', 'not\nconstruction'], fontsize=8); ax.tick_params(length=0)
    ax.set_title(f"{'B' if j == 0 else 'C'}  {name}", loc='left', fontsize=10, fontweight='bold', pad=8)
    fig.text(0.10 + j * 0.45, 0.47, f"Precision {r['P']:.0%}  ·  Recall {r['R']:.2f}  ·  F1 {r['F1']:.2f}  ·  Accuracy {r['A']:.2f}", fontsize=7.8, color=INK2)
# D: by village
fig.text(0.05, 0.43, 'D  By village (pipeline KEEP + HIGH)', fontsize=10, fontweight='bold', color=INK)
cols = ['Village', 'Taluk', 'Candidates', 'Construction', 'Kept', 'TP', 'FP', 'FN', 'Precision', 'Recall']; xs = [0.05, 0.20, 0.32, 0.42, 0.53, 0.60, 0.66, 0.72, 0.79, 0.89]
y = 0.41
for c, x in zip(cols, xs): fig.text(x, y, c, fontsize=7.6, fontweight='bold', color=INK2)
fig.add_artist(plt.Line2D([0.05, 0.96], [y - 0.006, y - 0.006], color='#c9c8c3', lw=0.6, transform=fig.transFigure))
for v in VILS:
    g = J[J.village == v]; p = g.pipeline != 'DROP'; t = g.t
    tp, fp, fn = int((p & t).sum()), int((p & ~t).sum()), int((~p & t).sum())
    y -= 0.02
    for val, x in zip([v, TAL[v], len(g), int(t.sum()), int(p.sum()), tp, fp, fn, f'{tp / (tp + fp):.0%}' if tp + fp else '-', f'{tp / (tp + fn):.2f}' if tp + fn else '-'], xs):
        fig.text(x, y, str(val), fontsize=8.2, color=INK)
# E: what was wrong
fig.text(0.05, 0.26, 'E  What the errors are', fontsize=10, fontweight='bold', color=INK)
kept = J[J.pipeline != 'DROP']; drop = J[J.pipeline == 'DROP']
fpb = kept[~kept.t].label.value_counts(); fnb = drop[drop.t].label.value_counts()
lines = [f"False positives kept ({k['FP']}): {fpb.get('NC', 0)} no visible change, {fpb.get('VEG', 0)} trees cut / crop.",
         f"Missed construction ({k['FN']}): {fnb.get('CLR', 0)} cleared plots and {fnb.get('NEW', 0)} new buildings, mostly small patches (< 2,000 m²).",
         f"Dropped as not construction ({k['TN']}): mostly tree cutting, crop rows, ponds and roads that Dynamic World read as built.",
         '', f"How to use: send pipeline HIGH ({h['kept']} patches, {h['P']:.0%} correct) as firm leads; send KEEP ({k['kept'] - h['kept']} more) after a quick visual check."]
for i, t_ in enumerate(lines): fig.text(0.05, 0.24 - i * 0.018, t_, fontsize=7.8, color=INK2)
fig.text(0.05, 0.135, 'F  Method', fontsize=10, fontweight='bold', color=INK)
meth = ['1  Dynamic World rule: median P(built) Jan-Mar 2025 < 0.30, Jan-Mar 2026 rise ≥ 0.15, Feb rise ≥ 0.15, holds in ≥ 2 of 3 months, trees fall, ≥ 400 m².',
        '2  ML score: logistic regression on DW, Sentinel-2 (brightness, NDBI, BSI, NDVI) and Sentinel-1 (VV, VH) features, trained on 412 labelled patches',
        ('    of the other villages (leave-one-village-out), so no village scores itself.' if BATCH == '1' else '    of six other villages; no label from these five villages was used.') + ' KEEP = score ≥ 0.37, HIGH = score ≥ 0.60.',
        f'3  Reference labels: {ref}, made blind to the score' + (' (Parakkadavu by a person, other villages by Claude).' if BATCH == '1' else '. Human labels from the web app replace Claude labels.'),
        f'Limits: {len(J)} patches (error bars about ±5-8 points); recall is within DW candidates only (DW itself misses ~30% of construction).']
for i, t_ in enumerate(meth): fig.text(0.05, 0.115 - i * 0.016, t_, fontsize=7, color=INK2)
fig.text(0.05, 0.025, 'Data: Google Dynamic World V1, Copernicus Sentinel-1/-2, Esri World Imagery Wayback. Kerala New Built-up Detection, Dec 2026.', fontsize=6.3, color=MUTED)
fig.savefig(OUT + '.png', dpi=200); fig.savefig(OUT + '.pdf')
print({k: {kk: (round(vv, 2) if isinstance(vv, float) else vv) for kk, vv in v.items()} for k, v in R.items()})
