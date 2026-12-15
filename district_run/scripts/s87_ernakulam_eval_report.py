"""Research-style PDF: Branch A (DW rule + L1) and Branch B (infill brightness rule) process and accuracy,
Ernakulam pilot 6 villages and all 59 plain units (56 with patches). Bihar document CSS, headless Chrome.
Out: ernakulam/PDF_Reports/7_DW_Pilot/Ernakulam_Plain_BranchA_BranchB_Evaluation.pdf"""
import csv, html, json, subprocess, datetime
from pathlib import Path
import pandas as pd
ROOT = Path('/Users/karan/Desktop/Kerala'); E = ROOT / 'district_run/ernakulam'; P = E / 'dw_pilot'; C = E / 'combined_plain'
PD = E / 'PDF_Reports/7_DW_Pilot'; CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'


def table(head, rows, num=(), cap=None):
    h = ''.join(f'<th class="{"num" if i in num else ""}">{x}</th>' for i, x in enumerate(head))
    b = ''.join('<tr>' + ''.join(f'<td class="{"num" if i in num else ""}">{x}</td>' for i, x in enumerate(r)) + '</tr>' for r in rows)
    c = f'<div class="tcap">{cap}</div>' if cap else ''
    return f'{c}<table><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table>'


def fig(src, cap, w=100): return f'<figure><img src="eval_fig/{src}" style="width:{w}%"><figcaption>{cap}</figcaption></figure>'


f3 = lambda x: f'{x:.2f}'
# ---------- Branch A pilot funnel ----------
VIL = ['Karukutty', 'Parakkadavu', 'Kunnukara', 'Kizhakkambalam', 'Mookkannoor', 'Edavanakkad']
cnt = {r['village']: r for r in csv.DictReader(open(P / 'run3/counts.csv'))}
ks = ['s1_base_lt_030', 's2_rise_015', 's3_feb_check', 's4_persist', 's5_trees_fall', 's6_patch_ge4', 'patches']
fun = [[v] + [f"{int(cnt[v][k]):,}" for k in ks] for v in VIL]
fun.append(['<b>Total</b>'] + [f"<b>{sum(int(cnt[v][k]) for v in VIL):,}</b>" for k in ks])

# ---------- Branch A metrics on labels ----------
S = pd.read_csv(C / 'branchA_scored_v2.csv'); V = pd.read_csv(C / 'branchA_scored_v3.csv').merge(S[['id', 'set']], on='id')
d = V[V.lab.notna() & (V.lab != 'UNSURE')]


def cmrows(g, cols, cuts=(0.40, 0.50, 0.60, 0.65)):
    y = g.lab.isin(['NEW', 'CLR']); out = [['Rule only', '-', int(y.sum()), int((~y).sum()), 0, 0, f3(y.mean()), '1.00', f3(2 * y.mean() / (1 + y.mean()))]]
    for c in cuts:
        for name, col in cols:
            k = g[col] >= c; tp, fp, fn, tn = int((k & y).sum()), int((k & ~y).sum()), int((~k & y).sum()), int((~k & ~y).sum())
            p, r = tp / max(tp + fp, 1), tp / max(tp + fn, 1)
            out.append([f'&ge; {c:.2f}', name, tp, fp, fn, tn, f3(p), f3(r), f3(2 * p * r / max(p + r, 1e-9))])
    return out, len(g), int(y.sum()), g.lab.value_counts().to_dict()


MOD = [('L1 v1', 'old_score'), ('L1 v3', 'score_v3_oof')]
pil_rows, pil_n, pil_pos, pil_lab = cmrows(d[d.set.str.startswith('Pilot')], MOD)
all_rows, all_n, all_pos, all_lab = cmrows(d, MOD)
src = V.src.value_counts().to_dict()
W = pd.read_csv(C / 'branchA_metrics_v2.csv'); W = W[W.view == 'weighted']
wrows = [[('Rule only' if r.cutoff == 'rule' else f'&ge; {float(r.cutoff):.2f}'), int(r.kept_all), int(r.TP), int(r.FP), int(r.FN), int(r.TN), f3(r.P), f3(r.R), f3(r.F1)]
         for r in W.itertuples() if r.cutoff in ('rule', '0.3', '0.4', '0.5', '0.6', '0.65', '0.8')]
cnt3 = {c: int((V.score_v3 >= c).sum()) for c in (0.4, 0.5, 0.65)}
labtxt = lambda L: ', '.join(f'{k} {v}' for k, v in sorted(L.items(), key=lambda t: -t[1]))

# ---------- model weights ----------
def wts(p, n=6):
    m = json.load(open(p)); w = sorted([(f, c) for f, c in zip(m['features'], m['coef']) if abs(c) > 1e-6], key=lambda t: -abs(t[1]))[:n]
    return m, w
m1, w1 = wts(ROOT / 'combined_pipeline/model/model_L1.json'); m3, w3 = wts(C / 'model_L1_v3.json')
wrow = [[f'{a[0]}', f'{a[1]:+.2f}', f'{b[0]}', f'{b[1]:+.2f}'] for a, b in zip(w1, w3)]

# ---------- Branch B ----------
icnt = {r['village']: r for r in csv.DictReader(open(P / 'infill/counts.csv'))}
pl_inf = pd.read_csv(P / 'infill/claude_labels_all.csv'); pil_b = pl_inf.claude_label.value_counts().to_dict()
pb_pos = pil_b.get('NEW', 0) + pil_b.get('CLR', 0); pb_jud = len(pl_inf) - pil_b.get('UNSURE', 0)
ic = pd.read_csv(C / 'infill_counts.csv'); ob = pd.read_csv(C / 'infill_openbuildings.csv')
smp = pd.read_csv(C / 'infill_check/claude_labels.csv'); full = pd.read_csv(C / 'infill_check/full/claude_labels.csv')
oob = ob.set_index('id').existing.to_dict()
smp['ex'] = smp.id.map(oob)
sb = smp[smp.claude_label != 'UNSURE']
brow = []
for nm, g in [('New list (no building in 2023)', sb[sb.ex == 0]), ('Repaint list (building in 2023)', sb[sb.ex == 1]), ('All sampled', sb)]:
    vc = g.claude_label.value_counts()
    brow.append([nm, len(g), int(vc.get('NEW', 0)), int(vc.get('CLR', 0)), int(vc.get('RENO', 0)), int(vc.get('NC', 0)) + int(vc.get('VEG', 0)), f3(g.claude_label.isin(['NEW', 'CLR']).mean())])
fb = full.claude_label.value_counts().to_dict(); fn_ = len(full)

css = (Path.home() / 'Desktop/GIS/Bihar_Construction_Assessment/01_Methodology/Bihar_New_Construction_Methodology.html').read_text()
css = css[css.index('<style>') + 7: css.index('</style>')].replace('Bihar New Construction Activity 2021-2026 \\2014  Methodology', 'Kerala New Built-up Detection \\2014  Ernakulam plain evaluation')
best = [r for r in all_rows if r[0] == '&ge; 0.50' and r[1] == 'L1 v3'][0]
pbest = [r for r in pil_rows if r[0] == '&ge; 0.50' and r[1] == 'L1 v3'][0]
wb50 = W[W.cutoff == '0.5'].iloc[0]

doc = f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Ernakulam plain: Branch A and Branch B evaluation</title><style>{css}
.cover{{background:#0d366b}} .tcap{{font-size:8.5pt;font-weight:600;margin:10px 0 4px}} .formula{{white-space:pre;font-size:8pt}} td,th{{font-size:8.3pt}}</style></head><body>
<div class="cover"><div class="in">
<div class="kicker">Kerala village built-up monitoring · evaluation report</div>
<h1>New construction in Ernakulam's plain villages: how the two-branch pipeline performs</h1>
<div class="sub">Branch A (Dynamic World rule + L1 logistic) and Branch B (Sentinel-2 infill brightness rule + 2023 building filter), evaluated on the 6 pilot villages and all 59 plain units (56 with detections). January-March 2025 against January-March 2026. Prepared {datetime.date.today():%d %B %Y}.</div>
</div>
<div class="img" style="background-image:url('eval_fig/F1_map.png');background-color:#fff;background-size:contain;background-repeat:no-repeat;background-position:center;top:150mm;bottom:25mm;left:12mm;right:12mm;border-radius:2mm"></div>
</div>

<section><h2><span class="n">1</span>Summary</h2>
<p class="lead">On the plain units of Ernakulam the Dynamic World rule finds {len(V):,} candidate patches. The L1 score at 0.50 keeps about {cnt3[0.5]:,} of them with precision {best[6]} and recall {best[7]} against {all_n:,} visually judged patches (unit-held-out scores). The infill branch works in the six pilot villages (precision {pb_pos / pb_jud:.2f}) but not in the census towns, where roof repainting dominates.</p>
<div class="kpis">
<div class="kpi"><div class="v">{len(V):,}</div><div class="l">Branch A patches, 59 plain units</div></div>
<div class="kpi"><div class="v">{best[6]}</div><div class="l">precision @0.50 (L1 v3, held-out)</div></div>
<div class="kpi"><div class="v">{best[7]}</div><div class="l">recall @0.50 (L1 v3, held-out)</div></div>
<div class="kpi"><div class="v">{pb_pos}</div><div class="l">extra buildings found by Branch B, pilot 6</div></div></div>
<h3>Key findings</h3><ul>
<li><b>The rule alone is not enough.</b> Only {all_pos / all_n:.0%} of rule patches are real construction; the L1 score is what lifts precision to 0.7-0.8.</li>
<li><b>Precision and recall trade cleanly with the cut-off.</b> 0.40 for coverage (recall ~0.75), 0.50 balanced, 0.60-0.65 for high precision (0.80+).</li>
<li><b>Retraining on all labels helps.</b> L1 v3 (trained on {m3["n_train"]:,} labels) beats v1 ({m1["n_train"]} labels) at every cut-off on the same patches.</li>
<li><b>Branch B transfers poorly.</b> Pilot precision {pb_pos / pb_jud:.2f}; in 53 town units only ~0.33 before and 0.48 after removing 2023 buildings. Branch B is parked for now.</li></ul>
<div class="callout"><b>Ground truth.</b> {src.get("human", 0)} patches labelled by a human reviewer in the review portal, {src.get("claude", 0) + src.get("claude_new", 0)} by Claude visual check on Esri Wayback (2025 vs 2026 captures); where both exist the human label is used. Human and Claude agree on construction vs not for 81% of overlapping patches.</div>
</section>

<section class="pb"><h2><span class="n">2</span>Study area and data</h2>
{table(['Set', 'Units', 'Terrain', 'Role'], [
 ['Pilot', '6 villages: ' + ', '.join(VIL), 'plain (median slope &lt; 5°)', 'rule design, first L1 training set'],
 ['Test A', '5 villages (Manjapra, Pallippuram, Thuravoor, Nayarambalam, Ezhikkara)', 'plain', 'second training set'],
 ['Plain census towns P1-P4, T1-T4', '48 town / unnamed units (Aluva, Paravur, Kanayannur, Kunnathunad, Kochi)', 'plain', 'held-out evaluation'],
 ['<b>All plain</b>', '<b>59 units, 56 with Branch A patches</b>', 'plain', 'this report']])}
<ul><li><b>Dynamic World V1</b>: monthly mean P(built), P(trees), P(crops) etc., Jan-Mar 2025 and 2026, 10 m.</li>
<li><b>Sentinel-2 SR</b> (Cloud Score+ &ge; 0.6) brightness, NDVI, NDBI, BSI, SWIR; <b>Sentinel-1</b> VV/VH, same months.</li>
<li><b>Google Open Buildings Temporal 2023</b>: building presence, used to separate new buildings from repainted roofs (Branch B).</li>
<li><b>Esri Wayback</b> (0.3-0.5 m): per-location real capture dates, one in Dec 2024-Apr 2025 and one in Dec 2025-Apr 2026, for visual truth.</li></ul>
</section>
<section class="pb"><h2><span class="n">2</span>Study area and pipeline (continued)</h2>
{fig('F1_map.png', '<b>Figure 1.</b> Ernakulam district: the 59 plain units (grey), the 6 pilot villages (dark grey) and every Branch A patch (black = L1 v3 score ≥ 0.50).', 88)}
{fig('F2_pipeline.png', '<b>Figure 2.</b> The two-branch pipeline. Branch A finds construction on open land with Dynamic World; Branch B looks for new roofs inside already built areas with Sentinel-2 and removes buildings already present in 2023.')}
</section>

<section class="pb"><h2><span class="n">3</span>Branch A: Dynamic World rule and L1 score</h2>
<h3>3.1 Filters</h3>
{table(['Step', 'Filter', 'Threshold', 'Purpose'], [
 ['A1', 'Not built before', 'median P(built) Jan-Mar 2025 &lt; 0.30', 'start from open land'],
 ['A2', 'Large rise', 'Jan-Mar 2026 median - 2025 median - village drift &ge; 0.15', 'real gain in built probability'],
 ['A3', 'February check', 'Feb 2026 - Feb 2025 - drift &ge; 0.15', 'clearest month must agree'],
 ['A4', 'Persistence', 'same-month rise &ge; 0.15 in &ge; 2 of Jan / Feb / Mar', 'not a single noisy scene'],
 ['A5', 'Trees fall', 'P(trees) 2026 &lt; 2025', 'trees replaced by built'],
 ['A6', 'Size', '&ge; 4 connected 10 m pixels (400 m²)', 'remove speckle'],
 ['A7', 'L1 logistic score', '32 features, keep score &ge; cut-off (0.40 / 0.50 / 0.65)', 'remove crop beds, tree cuts, noise']])}
<h3>3.2 Pixel funnel, pilot 6 villages</h3>
{table(['Village', 'A1 base &lt; 0.30', 'A2 rise', 'A3 Feb', 'A4 persist', 'A5 trees', 'A6 &ge; 4 px', 'Patches'], fun, num=range(1, 8), cap='Table 1. Pixels left after each filter (10 m pixels) and final patches.')}
<p>The rise test (A2) removes about 97% of the open-land pixels. The later checks remove a further third. Across all 59 plain units the rule gives <b>{len(V):,} patches</b>.</p>
{fig('F3_funnelA.png', '<b>Figure 3.</b> Branch A pixel funnel, pilot 6 villages (log scale). The rise test removes ~97% of open-land pixels.')}
</section><section class="pb"><h3>3.3 L1 logistic model</h3>
<p>Standardised features, L1 penalty, C = 0.3. v1 was trained on {m1["n_train"]} pilot + Test A patches; v3 on all {m3["n_train"]:,} judged plain patches. Largest weights:</p>
{table(['v1 feature', 'weight', 'v3 feature', 'weight'], wrow, num=(1, 3), cap='Table 2. Top L1 weights (positive = more likely construction).')}
</section>

<section class="pb"><h2><span class="n">4</span>Branch A accuracy</h2>
<h3>4.1 Pilot 6 villages</h3>
<p>{pil_n} judged patches ({labtxt(pil_lab)}); {pil_pos} construction (NEW + CLR). Scores are out-of-fold for v1 and unit-held-out for v3.</p>
{table(['Cut-off', 'Model', 'TP', 'FP', 'FN', 'TN', 'Precision', 'Recall', 'F1'], pil_rows, num=range(2, 9), cap='Table 3. Pilot 6 villages, Branch A.')}
<h3>4.2 All plain units (59), every judged patch</h3>
<p>{all_n:,} judged patches ({labtxt(all_lab)}); {all_pos} construction. Positive = NEW or CLR; UNSURE excluded.</p>
{table(['Cut-off', 'Model', 'TP', 'FP', 'FN', 'TN', 'Precision', 'Recall', 'F1'], all_rows, num=range(2, 9), cap='Table 4. All plain units, Branch A (counts are patches).')}
</section>

<section class="pb"><h2><span class="n">4</span>Branch A accuracy (continued)</h2>
{fig('F4_pr.png', '<b>Figure 4.</b> Precision (black) and recall (grey) against the L1 score cut-off; dashed = v1, solid = v3. Dotted line = rule-only precision; vertical line = 0.50.')}
{fig('F5_cm.png', '<b>Figure 5.</b> Confusion matrices at cut-off 0.50, L1 v3 (unit-held-out scores).', 80)}
</section>
<section class="pb"><h2><span class="n">4</span>Branch A accuracy (continued)</h2>
<h3>4.3 Stratified estimate for the whole plain population (v2 labels, L1 v1)</h3>
<p>Before the human labelling, 884 patches were judged in a stratified sample and weighted back to all {len(V):,} patches (weight = stratum size / sample size).</p>
{table(['Cut-off', 'Kept', 'TP', 'FP', 'FN', 'TN', 'Precision', 'Recall', 'F1'], wrows, num=range(1, 9), cap='Table 5. Weighted estimate, all 1,626 plain patches.')}
<p>Held-out units (never used in training) at 0.50: precision 0.85, recall 0.58. Bootstrap 95% CI at 0.50: precision 0.78-0.86, recall 0.61-0.75.</p>
<h3>4.4 Construction count by cut-off (L1 v3, all 1,626 patches)</h3>
{table(['Cut-off', 'Patches kept as construction', 'Expected precision', 'Expected recall'], [
 ['&ge; 0.40', f'{cnt3[0.4]:,}', [r for r in all_rows if r[0] == '&ge; 0.40' and r[1] == 'L1 v3'][0][6], [r for r in all_rows if r[0] == '&ge; 0.40' and r[1] == 'L1 v3'][0][7]],
 ['&ge; 0.50', f'{cnt3[0.5]:,}', best[6], best[7]],
 ['&ge; 0.65', f'{cnt3[0.65]:,}', [r for r in all_rows if r[0] == '&ge; 0.65' and r[1] == 'L1 v3'][0][6], [r for r in all_rows if r[0] == '&ge; 0.65' and r[1] == 'L1 v3'][0][7]]], num=(1, 2, 3))}
<h3>4.5 Why patches are missed or wrong</h3><ul>
<li><b>False negatives</b> are small (median 1,500 vs 3,450 m²), have darker 2026 roofs and sit in dense built-up context.</li>
<li><b>False positives</b> are mostly crop beds and trees cut for planting (NC / VEG); roof renovation is rare in Branch A.</li></ul>
</section><section class="pb"><h2><span class="n">4</span>Branch A examples</h2>{fig('F6_examplesA.png', '<b>Figure 6.</b> Examples on Esri Wayback (2025 before, 2026 after; yellow = detected patch). Top: true positives; middle: false positives (existing sheds, crop / clearing); bottom: missed small houses under tree canopy.')}
</section>

<section class="pb"><h2><span class="n">5</span>Branch B: infill brightness rule</h2>
<p>Branch B looks only <b>outside</b> Branch A patches (plus a 20 m buffer), for new roofs inside already-built areas that Dynamic World does not see.</p>
<h3>5.1 Filters</h3>
{table(['Step', 'Filter', 'Threshold'], [
 ['B1', 'Search area', 'outside Branch A patches + 20 m'],
 ['B2', 'Brightness jump', 'robust z of S2 brightness change vs village &ge; 2.5'],
 ['B3', 'Persistence', 'same-month rise above village p95 in &ge; 2 of Jan / Feb / Mar'],
 ['B4', 'Support', 'NDVI change &le; -0.05 or VH z &ge; 1.5'],
 ['B5', 'Not water, not already bright', 'water prob &lt; 0.5; brightness 2025 &lt; 0.14; &ge; 2 pixels'],
 ['B6', 'Five-check selection', 'Δbright &ge; 0.04, bright 2026 &ge; 0.10, ΔNDVI &le; -0.05, ΔVH &ge; 0, area &ge; 300 m²'],
 ['B7', 'Existing building (Open Buildings 2023)', 'presence &ge; 0.30 → REPAINT list, else NEW_INFILL']])}
<h3>5.2 Funnel</h3>
{table(['Set', 'B2-B5 candidates', 'B6 selected', 'B7 existing 2023', 'NEW_INFILL kept'], [
 ['Pilot 6 villages', f"{sum(int(r['candidates']) for r in icnt.values()):,}", f'{len(pl_inf)}', '-', f'{len(pl_inf)}'],
 ['53 other plain units', f'{int(ic.candidates.sum()):,}', f'{int(ic.selected.sum()):,}', f'{int((ob.existing == 1).sum()):,}', f'{int((ob.existing == 0).sum()):,}']], num=(1, 2, 3, 4), cap='Table 6. Branch B patches after each filter.')}
</section><section class="pb"><h2><span class="n">5</span>Branch B accuracy</h2>
<p><b>Pilot 6 villages:</b> all {len(pl_inf)} selected patches checked: {labtxt(pil_b)}. Precision (NEW + CLR) <b>{pb_pos / pb_jud:.2f}</b>: Branch B added {pb_pos} real buildings missed by Branch A.</p>
<p><b>53 plain units:</b> stratified sample of {len(smp)} patches (220 new list, 60 repaint list), Claude visual check:</p>
{table(['List', 'Judged', 'NEW', 'CLR', 'RENO', 'NC / VEG', 'Precision (raw)'], brow, num=range(1, 7), cap='Table 7. Branch B sample, 53 plain units.')}
<p>Weighted to all 3,633 patches: rule precision 0.33; after the 2023-building filter precision 0.48 with recall 0.92. A further full check of {fn_} new-list patches found {labtxt(fb)} ({fb.get("RENO", 0) / fn_:.0%} roof renovation). L1 on Branch B features gives AUC 0.46, so the score does not help.</p>
{fig('F7_branchB.png', '<b>Figure 7.</b> What Branch B patches really are: in the pilot villages 81% are new buildings; in the towns most are roof renovation (RENO).')}
{fig('F8_examplesB.png', '<b>Figure 8.</b> Branch B examples, towns. Top: new infill buildings; bottom: existing roofs repainted or replaced (RENO), the main error.')}
</section>

<section class="pb"><h2><span class="n">6</span>Conclusions and next steps</h2>
{table(['Branch', 'Where it works', 'Recommended setting', 'Precision', 'Recall'], [
 ['A: DW rule + L1 v3', 'all plain units', 'cut-off 0.50 (balanced) or 0.60 (precision)', f'{best[6]} / ' + [r for r in all_rows if r[0] == '&ge; 0.60' and r[1] == 'L1 v3'][0][6], f'{best[7]} / ' + [r for r in all_rows if r[0] == '&ge; 0.60' and r[1] == 'L1 v3'][0][7]],
 ['B: infill rule + OB 2023', 'rural pilot villages only', 'use only with visual check; parked for towns', f'{pb_pos / pb_jud:.2f} pilot, 0.48 towns', '-']])}
<ul><li>Use <b>L1 v3</b> for the Ernakulam plain ranking; 0.50 keeps ~{cnt3[0.5]:,} patches.</li>
<li>Other districts need their own labels: a 2-village Alappuzha test and the Thrissur plain run show lower precision with the Ernakulam model (coconut-canopy houses).</li>
<li>Branch B needs a stronger renovation filter (e.g. roof footprint change from VHR) before it can be used in towns.</li></ul>
<div class="callout"><b>Limits.</b> Truth is visual (Wayback), one capture per year; some locations lack a 2026 capture and are excluded. Labels are partly human, partly Claude. Patch-level counts, not building counts.</div>
</section></body></html>'''
PD.mkdir(parents=True, exist_ok=True)
h = PD / 'Ernakulam_Plain_BranchA_BranchB_Evaluation.html'; h.write_text(doc)
pdf = PD / 'Ernakulam_Plain_BranchA_BranchB_Evaluation.pdf'
subprocess.run([CHROME, '--headless=new', '--disable-gpu', '--no-pdf-header-footer', '--virtual-time-budget=10000', f'--print-to-pdf={pdf}', h.as_uri()], check=True, capture_output=True)
print(pdf)
