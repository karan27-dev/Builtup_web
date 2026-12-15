"""Eval of Thrissur 10 villages (Claude visual labels). Construction = NEW+CLR; NOIMG excluded."""
import json, pandas as pd
L = pd.read_csv('labels.csv')
A = pd.DataFrame([f['properties'] for f in json.load(open('dw_patches.geojson'))['features']])
B = pd.DataFrame([f['properties'] for f in json.load(open('infill_patches.geojson'))['features']])
A = A.merge(pd.read_csv('scores_A.csv')[['id', 'score']], on='id').merge(L, on='id'); A['br'] = 'A'
B = B.merge(L, on='id'); B['br'] = 'B'; B['score'] = None
P = pd.concat([A, B], ignore_index=True); P['pos'] = P.label.isin(['NEW', 'CLR'])
E = P[P.label != 'NOIMG']
def m(a, b, cut):
    ka = a.score >= cut if cut is not None else pd.Series(True, index=a.index)
    tp, fp = int((ka & a.pos).sum()), int((ka & ~a.pos).sum()); fn, tn = int((~ka & a.pos).sum()), int((~ka & ~a.pos).sum())
    btp, bfp = int(b.pos.sum()), int((~b.pos).sum())
    T, F = tp + btp, fp + bfp
    return dict(A_TP=tp, A_FP=fp, A_FN=fn, A_TN=tn, A_prec=tp / max(tp + fp, 1), A_rec=tp / max(tp + fn, 1),
                B_TP=btp, B_FP=bfp, B_prec=btp / max(btp + bfp, 1),
                AB_TP=T, AB_FP=F, AB_FN=fn, AB_prec=T / max(T + F, 1), AB_rec=T / max(T + fn, 1))
rows = []
for cut in [None, 0.40, 0.48, 0.50, 0.65]:
    rows.append(dict(village='TOTAL', cutoff='rule' if cut is None else cut, **m(E[E.br == 'A'], E[E.br == 'B'], cut)))
for (c, v), g in E.groupby(['village_code', 'village']):
    rows.append(dict(village=v, cutoff=0.48, **m(g[g.br == 'A'], g[g.br == 'B'], 0.48)))
M = pd.DataFrame(rows).round(3); M.to_csv('metrics.csv', index=False)
pd.set_option('display.width', 250); print(M.to_string(index=False))
print('\nlabel counts by branch'); print(pd.crosstab(P.br, P.label, margins=True))
F = P[P.pos]
S = F.groupby('village').agg(sites=('id', 'size'), NEW=('label', lambda s: (s == 'NEW').sum()), CLR=('label', lambda s: (s == 'CLR').sum()),
                             from_A=('br', lambda s: (s == 'A').sum()), from_B=('br', lambda s: (s == 'B').sum()), area_ha=('area_m2', lambda s: s.sum() / 1e4))
S['A_below_cut'] = F[(F.br == 'A') & (F.score < 0.48)].groupby('village').size().reindex(S.index).fillna(0).astype(int)
S = S.sort_values('sites', ascending=False).round(2); S.to_csv('final_new_clr_by_village.csv'); print('\nFINAL NEW+CLR list by village'); print(S.to_string()); print('total', len(F), round(F.area_m2.sum() / 1e4, 2), 'ha')
F[['id', 'br', 'village', 'label', 'score', 'area_m2', 'note']].to_csv('final_new_clr_sites.csv', index=False)
