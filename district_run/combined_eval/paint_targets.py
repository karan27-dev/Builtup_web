"""Paint-opportunity list per run: two categories
   NEW_CONSTRUCTION = NEW + CLR (any score, both branches)   ·   REPAINT = RENO (existing roof repainted / re-sheeted)
Eval: 'construction' (NEW+CLR positive) and 'paint opportunity' (NEW+CLR+RENO positive). Branch A decision = v4 core score
>= 0.70 where scores_A_core.csv exists, else whole-patch score >= 0.48; Branch B all kept. NOIMG excluded.
usage: python paint_targets.py <run_dir> [<run_dir> ...]   -> <run>/paint_targets_sites.csv, <run>/village_ranking.csv,
       and combined_eval/village_ranking_all.csv"""
import sys, os, json, pandas as pd
ALL = []
for O in sys.argv[1:]:
    run = os.path.basename(O.rstrip('/')); L = pd.read_csv(f'{O}/labels.csv')
    G = {f['properties']['id']: f['properties'] for gj in ('dw_patches', 'infill_patches') for f in json.load(open(f'{O}/{gj}.geojson'))['features']}
    core = os.path.exists(f'{O}/scores_A_core.csv')
    S = pd.read_csv(f'{O}/scores_A_core.csv').rename(columns={'score_core': 'a'}) if core else pd.read_csv(f'{O}/scores_A.csv').rename(columns={'score': 'a'})
    cut = 0.70 if core else 0.48
    d = L.merge(S[['id', 'a']], on='id', how='left')
    d['br'] = d.id.str[:2].map({'DW': 'A', 'IN': 'B'}); d['village'] = d.id.map(lambda i: G[i]['village']); d['area_m2'] = d.id.map(lambda i: G[i]['area_m2'])
    d['kept'] = (d.br == 'B') | (d.a >= cut); d = d[d.label != 'NOIMG']
    d['category'] = d.label.map({'NEW': 'new_construction', 'CLR': 'new_construction', 'RENO': 'repaint'}).fillna('')
    out = []
    for name, pos in (('construction (NEW+CLR)', {'NEW', 'CLR'}), ('paint opportunity (NEW+CLR+RENO)', {'NEW', 'CLR', 'RENO'})):
        y = d.label.isin(pos); tp = (d.kept & y).sum(); fp = (d.kept & ~y).sum(); fn = (~d.kept & y).sum()
        out.append(dict(run=run, metric=name, TP=tp, FP=fp, FN=fn, precision=round(tp / (tp + fp), 2), recall=round(tp / (tp + fn), 2)))
    print(pd.DataFrame(out).to_string(index=False))
    t = d[d.category != '']; t[['id', 'br', 'village', 'label', 'category', 'a', 'area_m2', 'note']].to_csv(f'{O}/paint_targets_sites.csv', index=False)
    R = t.groupby('village').apply(lambda g: pd.Series(dict(
        new_sites=(g.category == 'new_construction').sum(), new_ha=g[g.category == 'new_construction'].area_m2.sum() / 1e4,
        repaint_sites=(g.category == 'repaint').sum(), repaint_ha=g[g.category == 'repaint'].area_m2.sum() / 1e4)), include_groups=False)
    R['total_sites'] = R.new_sites + R.repaint_sites; R['run'] = run
    R = R.sort_values(['new_sites', 'total_sites'], ascending=False).round(2); R.to_csv(f'{O}/village_ranking.csv'); ALL.append(R)
V = pd.concat(ALL).reset_index().sort_values(['new_sites', 'total_sites'], ascending=False)
V.insert(0, 'rank_new', range(1, len(V) + 1)); V['rank_total'] = V.total_sites.rank(ascending=False, method='min').astype(int)
V.to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'village_ranking_all.csv'), index=False)
print(); print(V.to_string(index=False))
