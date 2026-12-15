"""Three research-style PDFs (plain, rolling, hilly) for every Ernakulam unit evaluated with DW rule + L1 filter.
Per village: DW patches, patches per decision group (TOP >= 0.65, HIGH 0.50-0.65, KEEP 0.40-0.50, DROP < 0.40),
patches selected (TOP+HIGH), patches labelled and labelled precision. Per set and per terrain: weighted confusion counts.
Full-label sets (pilot, Test A) are exact; sampled sets are weighted N_stratum / n_stratum (strata = groups used when sampling).
Run with the GIS venv. Output: PDF_Reports/7_DW_Pilot/terrain/Ernakulam_<Terrain>_DW_L1_Evaluation.pdf (+ csv)"""
import os, re, json, csv, subprocess, numpy as np, pandas as pd
ROOT = '/Users/karan/Desktop/Kerala'; P = f'{ROOT}/district_run/ernakulam/dw_pilot'
OUT = f'{ROOT}/district_run/ernakulam/PDF_Reports/7_DW_Pilot/terrain'; os.makedirs(OUT, exist_ok=True)
CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
TOP, HIGH, KEEP = 0.65, 0.50, 0.40
TER = {r['VILLAGE_CODE']: r for r in csv.DictReader(open(f'{ROOT}/district_run/ernakulam/village_terrain.csv'))}
NAME2CODE = {r['VILLAGE_NAME'].split(' (')[0]: c for c, r in TER.items() if r['VILLAGE_NAME']}
NAME2CODE.update({'Thrikkariyoor': '628038', 'Thrikkakara North': '628002'})
REM = json.load(open(f'{P}/remaining_groups.json'))
for g, vs in REM.items():
    for v in vs: NAME2CODE[v['name']] = str(v['code'])
def code_of(name):
    m = re.search(r'(\d{6})$', name)
    return m.group(1) if m else NAME2CODE.get(name.split(' (')[0])
def terrain_of(name): return TER[code_of(name)]['terrain']
def taluk_of(name): return TER[code_of(name)]['TALUK']
pos = lambda l: l in ('NEW', 'CLR', 'POS')
frames = []
# pilot: full labels, out-of-fold L1 scores
o = pd.read_csv(f'{P}/model_zoo/oof_scores.csv')[['id', 'village', 'Logistic L1 (sparse)']].rename(columns={'Logistic L1 (sparse)': 'score'})
L = pd.read_csv(f'{P}/human_check/final_labels_all_416.csv').set_index('id')
allp = pd.read_csv(f'{P}/final/patches_all.csv')[['id', 'village']]
o = allp.merge(o[['id', 'score']], on='id', how='left'); o['label'] = o.id.map(L.final_label); o['stratum'] = 'ALL'; o['set'] = 'Pilot (6 villages)'
frames.append(o)
b = pd.read_csv(f'{P}/batch2/scores_L1.csv')[['id', 'village', 'score']].merge(pd.read_csv(f'{P}/batch2/claude_labels.csv')[['id', 'claude_label']], on='id', how='left')
b = b.rename(columns={'claude_label': 'label'}); b['stratum'] = 'ALL'; b['set'] = 'Test A (5 villages)'; frames.append(b)
def sampled(path, G, setname):
    s = pd.read_csv(f'{path}/{G}/scores_L1.csv')
    lab = pd.read_csv(f'{path}/{G}/claude_labels.csv') if os.path.exists(f'{path}/{G}/claude_labels.csv') else pd.DataFrame(columns=['id', 'claude_label'])
    s = s.merge(lab[['id', 'claude_label']], on='id', how='left').rename(columns={'claude_label': 'label', 'pipeline': 'stratum'})
    s['set'] = setname; return s[['id', 'village', 'score', 'label', 'stratum', 'set']]
for G in ('G1', 'G2', 'G3', 'G4'): frames.append(sampled(f'{P}/groups', G, f'Group {G}'))
for G in ('P1', 'P2', 'P3', 'P4'): frames.append(sampled(f'{P}/plain_groups', G, f'Town group {G}'))
for G in REM:
    if os.path.exists(f'{P}/remaining/{G}/scores_L1.csv'): frames.append(sampled(f'{P}/remaining', G, f'Group {G}'))
D = pd.concat(frames, ignore_index=True)
D['terrain'] = D.village.map(terrain_of); D['taluk'] = D.village.map(taluk_of)
D['grp'] = np.where(D.score >= TOP, 'TOP', np.where(D.score >= HIGH, 'HIGH', np.where(D.score >= KEEP, 'KEEP', 'DROP')))
# weights
D['w'] = np.nan
for (st, sr), g in D.groupby(['set', 'stratum']):
    n = g.label.notna().sum()
    if n: D.loc[g.index, 'w'] = len(g) / n
D['judged'] = D.label.notna() & (D.label != 'UNSURE')
D['t'] = D.label.map(lambda l: pos(l) if isinstance(l, str) else np.nan)
D.to_csv(f'{OUT}/all_patches_with_scores_labels.csv', index=False)
def metrics(x, thr):
    x = x[x.judged]; w = x.w.values; t = x.t.astype(bool).values; p = (x.score >= thr).values if thr is not None else np.ones(len(x), bool)
    tp, fp, fn, tn = (w * (p & t)).sum(), (w * (p & ~t)).sum(), (w * (~p & t)).sum(), (w * (~p & ~t)).sum()
    P_ = tp / (tp + fp) if tp + fp else np.nan; R_ = tp / (tp + fn) if tp + fn else np.nan
    return dict(kept=tp + fp, TP=tp, FP=fp, FN=fn, TN=tn, P=P_, R=R_, F1=2 * tp / (2 * tp + fp + fn) if tp else np.nan, A=(tp + tn) / w.sum() if w.sum() else np.nan)
METH = [('Rule only (no filter)', None), ('<span class="sc">Top+High+Keep</span>, <i>p</i> ≥ 0.40', KEEP), ('<span class="sc">Top+High</span>, <i>p</i> ≥ 0.50', HIGH),
        ('<span class="sc">Top</span> only, <i>p</i> ≥ 0.65', TOP), ('<i>p</i> ≥ 0.80', 0.80)]
f2 = lambda v: '–' if v is None or (isinstance(v, float) and np.isnan(v)) else f'{v:.2f}'
f0 = lambda v: '–' if v is None or (isinstance(v, float) and np.isnan(v)) else f'{v:,.0f}'
css = open(f'{ROOT}/district_run/ernakulam/PDF_Reports/7_DW_Pilot/meeting/Pipeline_Explained_paper.html').read()
css = css[css.index('<style>') + 7: css.index('</style>')]
css += '\n.page{height:auto;min-height:297mm;page-break-after:always}\ntable.vt td{padding:.35mm 1.3mm;font-size:7.4pt}\ntable.vt th{font-size:7.4pt;padding:.6mm 1.3mm}\ntr.grp td{border-top:.4pt solid #000;padding-top:.8mm}\ntr.b td{font-weight:bold}\n.dim{font-weight:normal;font-size:7.4pt}'
summary_rows = []
for TERR in ('plain', 'rolling', 'hilly'):
    X = D[D.terrain == TERR]
    if X.empty: continue
    sets = list(dict.fromkeys(X.set))
    nvill = X.village.nunique(); npatch = len(X); nlab = int(X.judged.sum())
    A = {lab: metrics(X, thr) for lab, thr in METH}
    summary_rows.append(dict(terrain=TERR, villages=nvill, patches=npatch, labelled=nlab, **{f'P_{k}': A[l]['P'] for l, k in zip([m[0] for m in METH], ['rule', '040', '050', '065', '080'])}))
    # table 1: per set
    t1 = ''
    for st in sets:
        x = X[X.set == st]
        t1 += f"<tr><td>{st}</td><td class='n'>{x.village.nunique()}</td><td class='n'>{len(x)}</td><td class='n'>{int(x.judged.sum())}</td>" + ''.join(
            f"<td class='n'>{f2(metrics(x, thr)['P'])}</td>" for _, thr in METH[:4]) + f"<td class='n'>{f2(metrics(x, TOP)['R'])}</td></tr>"
    t1 += f"<tr class='b'><td>All {TERR} units</td><td class='n'>{nvill}</td><td class='n'>{npatch}</td><td class='n'>{nlab}</td>" + ''.join(f"<td class='n'>{f2(A[l]['P'])}</td>" for l, _ in METH[:4]) + f"<td class='n'>{f2(A[METH[3][0]]['R'])}</td></tr>"
    # table 2: confusion
    t2 = ''.join(f"<tr{' class=\"b\"' if thr == TOP else ''}><td>{lab}</td>" + ''.join(f"<td class='n'>{f0(A[lab][k])}</td>" for k in ('kept', 'TP', 'FP', 'FN', 'TN')) +
                 ''.join(f"<td class='n'>{f2(A[lab][k])}</td>" for k in ('P', 'R', 'F1', 'A')) + '</tr>' for lab, thr in METH)
    # table 3: per village
    t3 = ''
    for st in sets:
        x = X[X.set == st]
        t3 += f"<tr class='grp'><td colspan='11'><b>{st}</b></td></tr>"
        for v, g in x.groupby('village', sort=False):
            c = g.grp.value_counts(); sel = int(c.get('TOP', 0) + c.get('HIGH', 0)); j = g[g.judged]
            js = j[j.score >= HIGH]; pv = f2(js.t.mean()) if len(js) else '–'
            t3 += (f"<tr><td>{v}</td><td>{g.taluk.iloc[0]}</td><td class='n'>{len(g)}</td><td class='n'>{c.get('TOP', 0)}</td><td class='n'>{c.get('HIGH', 0)}</td>"
                   f"<td class='n'>{c.get('KEEP', 0)}</td><td class='n'>{c.get('DROP', 0)}</td><td class='n'><b>{sel}</b></td><td class='n'>{len(j)}</td><td class='n'>{int(j.t.sum()) if len(j) else 0}</td><td class='n'>{pv} <span class='dim'>({len(js)})</span></td></tr>")
    title = {'plain': 'Plain', 'rolling': 'Rolling', 'hilly': 'Hilly'}[TERR]
    slope = {'plain': 'mean slope < 5°', 'rolling': 'mean slope 5–10°', 'hilly': 'mean slope > 10°'}[TERR]
    extra = ''
    if TERR == 'hilly':
        extra = ('<p><b>Reference, Wayanad (separate district).</b> Five hilly villages, 636 patches, labelled on Sentinel-2 only: precision 0.27 (rule only), '
                 '0.43 at <i>p</i> ≥ 0.65 (old model). Hilly terrain needs its own labels and thresholds.</p>')
    html = f'''<!doctype html><html><head><meta charset="utf-8"><title>{title} units, Ernakulam</title><style>{css}</style></head><body>
<div class="page">
<div class="title">New Built-up Detection in {title} Units of Ernakulam District:<br>Dynamic World Rule with a Sparse Logistic Filter</div>
<div class="authors">Kerala New Built-up Detection · Ernakulam · {title} terrain ({slope}) · December 2026</div>
<div class="abstract"><b>Abstract.</b> We report every {title.lower()} census unit of Ernakulam processed so far: {nvill} units, {npatch:,} candidate patches from the Dynamic World rule,
of which {nlab} were labelled on Esri Wayback (0.3–0.5 m) and Sentinel-2. The rule alone has a precision of {f2(A[METH[0][0]]['P'])}; the L1 filter raises it to
{f2(A[METH[2][0]]['P'])} at <i>p</i> ≥ 0.50 and {f2(A[METH[3][0]]['P'])} at <i>p</i> ≥ 0.65 (recall {f2(A[METH[3][0]]['R'])} within candidates).</div><hr>
<h2>1. Method</h2>
<p><b>Stage 1 – Dynamic World rule.</b> A 10 m pixel is a candidate if P(built), median of January–March monthly means, is below 0.30 in 2025, rises by ≥ 0.15 in 2026
(after removing the village-wide median change), rises by ≥ 0.15 from February 2025 to February 2026, stays ≥ 0.15 above 2025 in at least two of January–March 2026,
and P(trees) falls. Connected candidates of ≥ 4 pixels (400 m²) form a patch.</p>
<p><b>Stage 2 – L1 logistic filter.</b> Each patch is scored 0–1 from Dynamic World probabilities, Sentinel-2 brightness and indices, Sentinel-1 VH/VV and patch size
(14 non-zero weights; trained on 556 labelled plain patches; no unit in this report except the pilot and Test A was used for training).
Groups: <span class="sc">Top</span> ≥ 0.65, <span class="sc">High</span> 0.50–0.65, <span class="sc">Keep</span> 0.40–0.50, <span class="sc">Drop</span> &lt; 0.40.
"Selected" = <span class="sc">Top</span> + <span class="sc">High</span>.</p>
<p><b>Evaluation.</b> Patches were labelled blind to the score as construction (new building or cleared building plot) or not (tree felling, crop, no change).
Pilot and Test A are fully labelled. Other groups were sampled at random within each decision group and weighted to all patches (counts are estimates).</p>
<h2>2. Results</h2>
<table><caption><b>Table 1.</b> Precision by village set and threshold; recall of <span class="sc">Top</span>.</caption>
<thead><tr><th>Set</th><th class="n">Units</th><th class="n">Patches</th><th class="n">Labelled</th><th class="n">Rule only</th><th class="n">≥ 0.40</th><th class="n">≥ 0.50</th><th class="n">≥ 0.65</th><th class="n">Recall ≥ 0.65</th></tr></thead>
<tbody>{t1}</tbody></table>
<table><caption><b>Table 2.</b> Confusion counts, all {title.lower()} units (weighted).</caption>
<thead><tr><th style="width:32%">Method</th><th class="n">Kept</th><th class="n">TP</th><th class="n">FP</th><th class="n">FN</th><th class="n">TN</th><th class="n">Precision</th><th class="n">Recall</th><th class="n">F1</th><th class="n">Accuracy</th></tr></thead>
<tbody>{t2}</tbody></table>
<div class="fn">TP: kept and construction; FP: kept, not construction; FN: construction dropped; TN: correctly dropped. Recall is within the rule's candidates.</div>
{extra}
</div>
<div class="page">
<h2>3. Per-village detections</h2>
<table class="vt"><caption><b>Table 3.</b> Patches per village: Dynamic World candidates, decision groups, selected (<span class="sc">Top+High</span>), labelled patches, construction among them,
and labelled precision of selected patches (number labelled in brackets).</caption>
<thead><tr><th>Village / unit</th><th>Taluk</th><th class="n">DW patches</th><th class="n">Top</th><th class="n">High</th><th class="n">Keep</th><th class="n">Drop</th><th class="n">Selected</th>
<th class="n">Labelled</th><th class="n">Constr.</th><th class="n">Precision sel.</th></tr></thead><tbody>{t3}</tbody></table>
<div class="fn">Per-village precision rests on few labelled patches and is indicative only; set-level figures (Tables 1–2) are the reliable ones.
Labels: Parakkadavu by a human analyst, all others by Claude on imagery (77% agreement with the human on 100 shared patches).</div>
</div></body></html>'''
    h = f'{OUT}/Ernakulam_{title}_DW_L1_Evaluation.html'; open(h, 'w').write(html)
    subprocess.run([CHROME, '--headless=new', '--disable-gpu', '--no-pdf-header-footer', f'--print-to-pdf={h[:-5]}.pdf', 'file://' + h], capture_output=True)
    X.to_csv(f'{OUT}/Ernakulam_{title}_patches.csv', index=False)
    print(TERR, nvill, npatch, nlab, {k[:12]: round(v['P'], 2) for k, v in A.items()})
pd.DataFrame(summary_rows).to_csv(f'{OUT}/terrain_summary.csv', index=False)
