"""One-page comparison of model types for the precision filter (6 Ernakulam villages). Run with the GIS venv."""
import pandas as pd, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from PIL import Image
O = '/Users/karan/Desktop/Kerala/district_run/ernakulam/dw_pilot/model_zoo'
OUT = '/Users/karan/Desktop/Kerala/district_run/ernakulam/PDF_Reports/7_DW_Pilot/Ernakulam6_Model_Comparison'
plt.rcParams.update({'font.family': 'Helvetica Neue', 'font.size': 8.5})
INK, INK2, MUTED, NAVY = '#0b0b0b', '#52514e', '#8a8984', '#0d366b'
R = pd.read_csv(f'{O}/results.csv').sort_values('precision_at_recall80', ascending=False).reset_index(drop=True)
fig = plt.figure(figsize=(8.27, 11.69))
fig.text(0.05, 0.962, 'Which model filters false positives best? 14 models compared', fontsize=14, fontweight='bold', color=INK)
fig.text(0.05, 0.944, '412 labelled DW patches, six Ernakulam plain villages · same 32 features · leave-one-village-out (train on 5, test on the 6th)', fontsize=8, color=INK2)
cols = ['Model', 'AUC', 'Precision\n@ recall 0.80', 'TP', 'FP', 'FN', 'TN', 'F1', 'Accuracy', 'Precision\ntop 30 %', 'Human\nAUC']
xs = [0.05, 0.38, 0.44, 0.53, 0.58, 0.63, 0.68, 0.74, 0.79, 0.85, 0.91]
y = 0.915
for c, x in zip(cols, xs): fig.text(x, y, c, fontsize=7.2, fontweight='bold', color=INK2, va='top')
fig.add_artist(plt.Line2D([0.05, 0.97], [y - 0.024, y - 0.024], color='#c9c8c3', lw=0.6, transform=fig.transFigure))
y -= 0.036
for i, r in R.iterrows():
    cur = 'current' in r.model; best = i == 0
    vals = [r.model, f'{r.AUC:.3f}', f'{r.precision_at_recall80:.0%}', r.TP, r.FP, r.FN, r.TN, f'{r.F1:.2f}', f'{r.accuracy:.2f}', f'{r.precision_top30:.0%}', f'{r.human_AUC:.3f}']
    if best or cur: fig.patches.append(plt.Rectangle((0.045, y - 0.006), 0.93, 0.019, transform=fig.transFigure, fc='#e4eefb' if best else '#f3f2ef', ec='none'))
    for v, x in zip(vals, xs): fig.text(x, y, str(v), fontsize=7.6, color=INK, fontweight='bold' if best else 'normal')
    y -= 0.0205
fig.text(0.05, y - 0.005, 'Blue = best precision at the same recall · grey = model used so far. Precision @ recall 0.80: threshold set so that 80 % of construction patches are kept.',
         fontsize=6.6, color=MUTED)
ax = fig.add_axes([0.08, 0.26, 0.50, 0.26]); im = Image.open(f'{O}/pr_curves.png'); ax.imshow(im); ax.axis('off')
fig.text(0.05, 0.525, 'Precision vs recall (best models and current)', fontsize=10, fontweight='bold', color=INK)
best, cur = R.iloc[0], R[R.model.str.contains('current')].iloc[0]
lines = ['What we learnt', '',
         f'• All good models land in a narrow band: AUC 0.79-0.83.',
         f'• Best: {best.model.split(" (")[0]} - precision {best.precision_at_recall80:.0%}',
         f'  vs {cur.precision_at_recall80:.0%} now, FP {best.FP} vs {cur.FP}.',
         '• Tree models (RF, XGBoost, LightGBM) and the',
         '  neural net do not beat the linear model: with',
         '  ~400 labels they overfit village-specific detail.',
         '• Naive Bayes and MLP are clearly worse.',
         '• The limit is the information in 10 m pixels,',
         '  not the model: tree cutting and new building',
         '  look alike at 10 m.', '',
         'To push FP lower', '',
         '• More labels (human) from more villages.',
         '• Sharper inputs: Sentinel-2 10 m texture,',
         '  November 2026 image, Google Open Buildings,',
         '  or a building model on 0.5 m imagery.',
         '• Keep the Claude/human visual check on the',
         '  final list (precision 67% to ~80%).']
for i, t in enumerate(lines): fig.text(0.62, 0.50 - i * 0.0125, t, fontsize=7.8 if t not in ('What we learnt', 'To push FP lower') else 9, color=INK if t in ('What we learnt', 'To push FP lower') else INK2,
                                       fontweight='bold' if t in ('What we learnt', 'To push FP lower') else 'normal')
fig.text(0.05, 0.22, 'Models tried', fontsize=10, fontweight='bold', color=INK)
desc = ['Linear: logistic regression (L2, current), sparse L1 logistic · Probabilistic: Gaussian Naive Bayes · Distance: k-nearest neighbours (k = 25)',
        'Kernel: support vector machine, RBF kernel · Bagged trees: random forest (600 trees), extra trees (800 trees)',
        'Boosted trees: AdaBoost, scikit-learn gradient boosting, XGBoost, LightGBM (shallow trees, strong regularisation for small data)',
        'Neural: 2-layer MLP (32-16) with early stopping · Ensembles: stacking (LR + RF + XGBoost + SVM -> logistic) and rank-average of the top 3',
        'Features: DW probabilities and their change, DW label frequency, Sentinel-2 Jan-Mar NDVI / NDBI / BSI / brightness / SWIR, Sentinel-1 VV / VH,',
        '2 km built context, patch size. Labels: 100 human (Parakkadavu) + 308 Claude; construction = new building or cleared site.',
        'Human-only AUC = the same out-of-fold scores evaluated on the 100 human-labelled patches only.']
for i, t in enumerate(desc): fig.text(0.05, 0.20 - i * 0.016, t, fontsize=7, color=INK2)
fig.text(0.05, 0.03, 'Literature: tree ensembles and SVM often lead with large Sentinel-2 samples; with small samples results converge (see report sources).', fontsize=6.5, color=MUTED)
fig.savefig(OUT + '.png', dpi=200); fig.savefig(OUT + '.pdf'); print('ok')
