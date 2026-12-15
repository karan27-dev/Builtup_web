"""Branch A metrics for all Ernakulam plain units, every score cut-off. Two views:
 (1) judged patches as counted (raw)  (2) sample-weighted estimate for ALL patches (w = N_stratum/n_stratum).
Output: combined_plain/branchA_metrics.csv"""
import pandas as pd, numpy as np
O = '/Users/karan/Desktop/Kerala/district_run/ernakulam/combined_plain'
d = pd.read_csv(f'{O}/branchA_scored.csv'); d.loc[d.set == 'Group G1', 'w'] = 1.0
j = d[d.judged & (d.label != 'UNSURE')].copy(); j['pos'] = j.label.isin(['NEW', 'CLR'])
CUTS = [None, 0.30, 0.40, 0.50, 0.60, 0.65, 0.70, 0.80, 0.90]
rows = []
for c in CUTS:
    k = np.ones(len(j), bool) if c is None else (j.score >= c).values
    p = j.pos.values; w = j.w.values
    for view, ww in (('raw', np.ones(len(j))), ('weighted', w)):
        tp, fp, fn, tn = ww[k & p].sum(), ww[k & ~p].sum(), ww[~k & p].sum(), ww[~k & ~p].sum()
        pr = tp / (tp + fp) if tp + fp else np.nan; rc = tp / (tp + fn)
        rows.append(dict(view=view, cutoff='rule only' if c is None else c, kept=round(tp + fp, 1), TP=round(tp, 1), FP=round(fp, 1), FN=round(fn, 1), TN=round(tn, 1),
                         precision=round(pr, 3), recall=round(rc, 3), F1=round(2 * pr * rc / (pr + rc), 3), accuracy=round((tp + tn) / ww.sum(), 3),
                         patches_kept_all=int(len(d) if c is None else (d.score >= c).sum())))
M = pd.DataFrame(rows); M.to_csv(f'{O}/branchA_metrics.csv', index=False)
print('units', d.village_code.nunique(), 'patches', len(d), 'judged (no UNSURE)', len(j), 'construction', int(j.pos.sum()))
print(M.to_string(index=False))
