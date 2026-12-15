"""Eval of 10 random plain villages (unseen), approach v4 vs old. Claude visual labels; construction = NEW+CLR; NOIMG excluded.
Branch A: old = whole-patch L1 score @0.48 ; v4 = bright-core (top 20% px) score @0.70.
Branch B: all kept (rule) ; plus B-score tiers (model_B, never trained on these villages)."""
import json, pandas as pd
L = pd.read_csv('labels.csv')
A = pd.DataFrame([f['properties'] for f in json.load(open('dw_patches.geojson'))['features']])
A = A.merge(pd.read_csv('scores_A.csv')[['id', 'score']], on='id').merge(pd.read_csv('scores_A_core.csv')[['id', 'score_core']], on='id', how='left').merge(L, on='id')
B = pd.DataFrame([f['properties'] for f in json.load(open('infill_patches.geojson'))['features']]).merge(pd.read_csv('scores_B.csv'), on='id', how='left').merge(L, on='id')
for d in (A, B): d['pos'] = d.label.isin(['NEW', 'CLR'])
Ae, Be = A[A.label != 'NOIMG'], B[B.label != 'NOIMG']
def cm(keep, pos):
    tp, fp, fn, tn = int((keep & pos).sum()), int((keep & ~pos).sum()), int((~keep & pos).sum()), int((~keep & ~pos).sum())
    return tp, fp, fn, tn
def row(name, a, b, akeep, bkeep):
    t = cm(akeep, a.pos); u = cm(bkeep, b.pos)
    T, F, N = t[0] + u[0], t[1] + u[1], t[2] + u[2]
    return dict(setting=name, A_TP=t[0], A_FP=t[1], A_FN=t[2], A_TN=t[3], A_prec=t[0] / max(t[0] + t[1], 1), A_rec=t[0] / max(t[0] + t[2], 1),
                B_TP=u[0], B_FP=u[1], B_FN=u[2], B_prec=u[0] / max(u[0] + u[1], 1), B_rec=u[0] / max(u[0] + u[2], 1),
                AB_TP=T, AB_FP=F, AB_FN=N, AB_prec=T / max(T + F, 1), AB_rec=T / max(T + N, 1))
allB = pd.Series(True, index=Be.index)
rows = [row('rule only (no scores)', Ae, Be, pd.Series(True, index=Ae.index), allB),
        row('OLD: A whole-patch>=0.48, B all', Ae, Be, Ae.score >= .48, allB),
        row('v4: A core>=0.70, B all', Ae, Be, Ae.score_core >= .70, allB),
        row('v4 + B score>=0.40', Ae, Be, Ae.score_core >= .70, Be.bscore >= .40),
        row('v4 + B score>=0.50', Ae, Be, Ae.score_core >= .70, Be.bscore >= .50),
        row('v4 + B score>=0.60', Ae, Be, Ae.score_core >= .70, Be.bscore >= .60)]
M = pd.DataFrame(rows).round(2); M.to_csv('metrics.csv', index=False)
pd.set_option('display.width', 250); print(M.to_string(index=False))
def auc(s, y):
    s, y = s[s.notna()], y[s.notna()]; r = s.rank(); p = y.sum(); n = len(y) - p
    return round((r[y].sum() - p * (p + 1) / 2) / (p * n), 3)
print('\nAUC  A old', auc(Ae.score, Ae.pos), '| A core', auc(Ae.score_core, Ae.pos), '| B score', auc(Be.bscore, Be.pos))
print('\nB tiers'); print(Be.groupby('btier').pos.agg(['size', 'sum', 'mean']).round(2))
V = []
for v in sorted(set(Ae.village) | set(Be.village)):
    a, b = Ae[Ae.village == v], Be[Be.village == v]
    r = row(v, a, b, a.score_core >= .70, pd.Series(True, index=b.index)); o = row(v, a, b, a.score >= .48, pd.Series(True, index=b.index))
    V.append(dict(village=v, A_prec_old=o['A_prec'], A_rec_old=o['A_rec'], A_prec_v4=r['A_prec'], A_rec_v4=r['A_rec'], B_prec=r['B_prec'], AB_prec_v4=r['AB_prec'], AB_rec_v4=r['AB_rec']))
V = pd.DataFrame(V).round(2); V.to_csv('metrics_by_village.csv', index=False); print('\nper village'); print(V.to_string(index=False))
AB = pd.concat([A.assign(br='A'), B.assign(br='B')], ignore_index=True); print('\nlabels'); print(pd.crosstab(AB.br, AB.label, margins=True))
F = pd.concat([A.assign(br='A'), B.assign(br='B')]); F = F[F.pos]
S = F.groupby('village').agg(sites=('id', 'size'), NEW=('label', lambda s: (s == 'NEW').sum()), CLR=('label', lambda s: (s == 'CLR').sum()),
                             from_A=('br', lambda s: (s == 'A').sum()), from_B=('br', lambda s: (s == 'B').sum()), area_ha=('area_m2', lambda s: s.sum() / 1e4)).sort_values('sites', ascending=False).round(2)
S.to_csv('final_new_clr_by_village.csv'); print('\nFINAL NEW+CLR'); print(S.to_string()); print('total', len(F), round(F.area_m2.sum() / 1e4, 2), 'ha')
F[['id', 'br', 'village', 'label', 'score', 'score_core', 'bscore', 'area_m2', 'note']].to_csv('final_new_clr_sites.csv', index=False)
