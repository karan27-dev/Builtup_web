"""Research-style PDF for the Dynamic World-only pilot (6 plain villages, Ernakulam). Bihar document CSS, headless Chrome."""
import csv, html, subprocess, collections, datetime
from pathlib import Path
ROOT = Path('/Users/karan/Desktop/Kerala'); P = ROOT / 'district_run/ernakulam/dw_pilot'; M = P / 'final/maps'
PD = ROOT / 'district_run/ernakulam/PDF_Reports/7_DW_Pilot'
CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'; E = html.escape
PA = list(csv.DictReader(open(P / 'final/patches_all.csv')))
CNT = {r['village']: r for r in csv.DictReader(open(P / 'run3/counts.csv'))}
L3 = [r for r in csv.DictReader(open(P / 'run3/labels_claude.csv')) if r['label'] != 'UNC']; c3 = collections.Counter(r['label'] for r in L3)
B = list(csv.DictReader(open(P / 'eval/blocks_labelled.csv')))
def cm(pos):
    tp = sum(r['pred'] == '1' and r['truth'] in pos for r in B); fp = sum(r['pred'] == '1' and r['truth'] not in pos for r in B)
    fn = sum(r['pred'] == '0' and r['truth'] in pos for r in B); tn = len(B) - tp - fp - fn
    p = tp / (tp + fp); rc = tp / (tp + fn); return tp, fp, fn, tn, p, rc, 2 * p * rc / (p + rc)
A, N = cm(('NEW', 'CLR')), cm(('NEW',))
def table(head, rows, num=()):
    h = ''.join(f'<th class="{"num" if i in num else ""}">{E(x)}</th>' for i, x in enumerate(head))
    b = ''.join('<tr>' + ''.join(f'<td class="{"num" if i in num else ""}">{x}</td>' for i, x in enumerate(r)) + '</tr>' for r in rows)
    return f'<table><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table>'
def fig(src, cap): return f'<figure><img src="{src}" style="width:100%"><figcaption>{cap}</figcaption></figure>'
VIL = ['Karukutty', 'Parakkadavu', 'Kunnukara', 'Kizhakkambalam', 'Mookkannoor', 'Edavanakkad']
TAL = dict(Karukutty='Aluva', Parakkadavu='Aluva', Kunnukara='Paravur', Kizhakkambalam='Kunnathunad', Mookkannoor='Aluva', Edavanakkad='Kochi')
vrows = []
for v in VIL:
    g = [r for r in PA if r['village'] == v]; ha = sum(float(r['area_m2']) for r in g) / 1e4
    vrows.append([E(v), TAL[v], len(g), f'{ha:.1f}', f"{int(CNT[v]['conf_base_lt_020']) / 100:.1f}", f"{int(CNT[v]['pending_nov']) / 100:.1f}"])
tot = sum(float(r['area_m2']) for r in PA) / 1e4
css = (Path.home() / 'Desktop/GIS/Bihar_Construction_Assessment/01_Methodology/Bihar_New_Construction_Methodology.html').read_text()
css = css[css.index('<style>') + 7: css.index('</style>')].replace('Bihar New Construction Activity 2021-2026 \\2014  Methodology', 'Kerala New Built-up Detection \\2014  Dynamic World-only pilot')
plates = ''.join(f'<section class="pb"><h3>{v}</h3>' + fig(f'../../dw_pilot/final/maps/{i + 1:02d}_{v}.png', f'<b>Figure {i + 3}.</b> {v}: detected patches (red, yellow ring scaled by area) on the latest Esri Wayback mosaic; right: key numbers, rule funnel and the three largest patches before and after.') + '</section>' for i, v in enumerate(VIL))
doc = f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Dynamic World-only pilot, Ernakulam</title><style>{css}
.cover{{background:#0d366b}} img{{max-width:100%}}</style></head><body>
<div class="cover"><div class="in">
<div class="kicker">Kerala village built-up monitoring · method pilot</div>
<h1>Can Dynamic World alone find new buildings? A six-village pilot in Ernakulam</h1>
<div class="sub">Built probability from Google Dynamic World, January-March 2025 against January-March 2026, checked against dated high-resolution imagery. Prepared {datetime.date.today():%d %B %Y}.</div>
</div>
<div class="img" style="background-image:url('../../dw_pilot/final/maps/00_Pilot_Overview.png');background-color:#fff;top:105mm;bottom:55mm;left:12mm;right:12mm;border-radius:2mm"></div>
</div>

<section><h2><span class="n">1</span>Summary</h2>
<p class="lead">Using only the Dynamic World built probability, we flagged {len(PA)} patches ({tot:.1f} ha) of new built-up land in six plain villages. About four in ten are real construction (new building or a freshly cleared building plot); about one in eight is a finished new building.</p>
<div class="kpis">
<div class="kpi"><div class="v">{len(PA)}</div><div class="l">candidate patches, {tot:.1f} ha</div></div>
<div class="kpi"><div class="v">{A[4]:.2f}</div><div class="l">precision, construction (blocks)</div></div>
<div class="kpi"><div class="v">{A[5]:.2f}</div><div class="l">recall, construction (blocks)</div></div>
<div class="kpi"><div class="v">{A[6]:.2f}</div><div class="l">F1, construction (blocks)</div></div></div>
<h3>Key findings</h3><ul>
<li><b>P(built) is a confidence, not a building map.</b> Below 0.2 no pixel had a roof (0 of 24); between 0.2 and 0.5 only about one in five did; even above 0.5 only half.</li>
<li><b>The 0.15 rise does the work.</b> Of 6,500 ha with base &lt; 0.3, the rise test leaves 184 ha; the February check, persistence, trees-fall and size tests remove about another 30% (to 126 ha).</li>
<li><b>Compare the same month only.</b> DW built in November is about half of February everywhere, so mixing months rejects real buildings.</li>
<li><b>Tree cutting is the main false alarm.</b> When trees are cut, DW moves the lost tree probability into built, not into bare soil or crops, so DW alone cannot tell clearing for a house from clearing for a crop.</li>
<li><b>Recall is reasonable for sites, low for single houses.</b> In 162 random 100 m blocks the rule found 7 of 10 construction blocks, but only 2 of 4 new houses.</li></ul>
<div class="callout"><b>Status.</b> All labels were made by one labeller (Claude) on Esri Wayback and Sentinel-2. Samples are small (40 patches, 162 blocks, 72 pixels), so every figure has a wide error bar. A human check of the same samples is the next step.</div>
</section>

<section class="pb"><h2><span class="n">2</span>Study area: the six pilot villages</h2>
<p>All six are in the plain terrain group of Ernakulam district (mean slope below 5°), so slope and shadow do not distort the signal. They cover inland Aluva and Kunnathunad, the Periyar side of Paravur and the coastal island of Edavanakkad, and range from low to high building activity.</p>
{table(['Village', 'Taluk', 'Patches', 'New ha', 'of which base < 0.2 (ha)', 'Pending, Nov only (ha)'], vrows, num=(2, 3, 4, 5))}
{fig('../../dw_pilot/final/maps/00_Pilot_Overview.png', '<b>Figure 1.</b> Pilot villages within Ernakulam district.')}
</section>

<section class="pb"><h2><span class="n">3</span>Data and months</h2>
<ul><li><b>Dynamic World V1</b> (Google): per-pixel probability of 9 land-cover classes from every Sentinel-2 scene with &lt; 35% cloud, 10 m. We use the <i>built</i> and <i>trees</i> bands, averaged per month.</li>
<li><b>Months:</b> January, February and March, the months that are cloud-free in all 14 districts in at least 4 of 5 years (2021-2025). November is used only to flag changes after March 2026.</li>
<li><b>Checks:</b> Esri World Imagery Wayback (0.3-0.5 m), the latest capture on or before March 2025 and the latest capture (December 2025 - April 2026), and Sentinel-2 February 2025 and 2026 composites (Cloud Score+ cs_cdf &ge; 0.6).</li></ul>
<h3>What P(built) means on the ground</h3>
<p>72 random pixels, 12 in each band of P(built), were shown on Wayback February 2025 without their values and labelled roof, part roof, paved or none.</p>
{table(['P(built), median Jan-Mar 2025', '0-0.1', '0.1-0.2', '0.2-0.3', '0.3-0.4', '0.4-0.5', '&ge; 0.5'], [['roof / part roof / paved', '0 of 12', '0 of 12', '3 of 12', '2 of 12', '2 of 12', '6 of 12']])}
</section>

<section class="pb"><h2><span class="n">4</span>The rule and how we got there</h2>
<div class="formula" style="white-space:pre;font-size:8pt">base   = median of monthly mean P(built), Jan, Feb, Mar 2025
now    = median of monthly mean P(built), Jan, Feb, Mar 2026
drift  = village median of the per-pixel change (removed before testing)

NEW BUILT-UP if   base &lt; 0.30                                 (not built before)
              and now - base - drift &ge; 0.15                    (large rise)
              and Feb 2026 - Feb 2025 - drift &ge; 0.15            (team check, clearest month)
              and the same-month rise &ge; 0.15 in &ge; 2 of Jan/Feb/Mar 2026   (it lasts)
              and P(trees) falls                               (trees replaced)
              and the patch is &ge; 4 pixels (400 m&sup2;)
PENDING   if   base &lt; 0.30 and only Nov 2026 - Nov 2025 &ge; 0.15  (confirm in Feb 2027)</div>
{table(['Run', 'Rule', 'What we learned'], [
 ['1', 'base &lt; 0.3 and now &ge; 0.3 (median of Jan, Feb, Mar, Nov), crops fall', '14% of patches were new buildings; 0.3 is crossed by small noise; crops are ~0.06 everywhere so the crop test does nothing'],
 ['2', 'Feb 2025 base, every later month +0.15, next 2 months must hold', 'November is half of February: 5 of 9 real buildings were thrown out as "temporary"'],
 ['3', 'median Jan-Mar base and now, same-month persistence, trees fall', 'final rule; precision 0.39 and recall 0.70 for construction'],
 ['test', 'add bare, grass, crops, shrub changes', 'F1 0.73 on training labels but 0.44-0.47 on new labels: does not generalise, not used']])}
</section>

<section class="pb"><h2><span class="n">5</span>Results by village</h2>
<p>Every patch has its own card (Wayback before and latest, Sentinel-2 February 2025 and 2026, DW values, coordinates as longitude, latitude) in the village PDFs listed in section 8.</p></section>
{plates}

<section class="pb"><h2><span class="n">6</span>Evaluation</h2>
{fig('../../dw_pilot/final/maps/07_Evaluation.png', '<b>Figure 9.</b> Four independent checks: calibration, rule funnel, patch precision and block confusion matrices.')}
{table(['Check', 'Sample', 'Precision', 'Recall', 'F1'], [
 ['Random detected patches: new building', f'{len(L3)} patches', f"{c3['NEW'] / len(L3):.2f}", '-', '-'],
 ['Random detected patches: construction-related', f'{len(L3)} patches', f"{(c3['NEW'] + c3['CLR'] + c3['NEAR']) / len(L3):.2f}", '-', '-'],
 ['Random blocks: new building + cleared site', f'{len(B)} blocks (10 with change)', f'{A[4]:.2f}', f'{A[5]:.2f}', f'{A[6]:.2f}'],
 ['Random blocks: new building only', f'{len(B)} blocks (4 with change)', f'{N[4]:.2f}', f'{N[5]:.2f}', f'{N[6]:.2f}']], num=(2, 3, 4))}
<h3>Confusion matrix, random blocks (new building + cleared site)</h3>
{table(['', 'Detected', 'Not detected'], [['Change on Wayback', f'TP {A[0]}', f'FN {A[2]}'], ['No change', f'FP {A[1]}', f'TN {A[3]}']], num=(1, 2))}
<p>False positives in the patch sample: {c3['VEG']} tree cutting or new planting, {c3['NC']} with no change visible at 0.5 m. Missed: one house under construction, one new house and one small clearing.</p>
</section>

<section class="pb"><h2><span class="n">7</span>Limitations and next steps</h2><ul>
<li><b>One labeller, small samples.</b> Precision and recall can move by &plusmn;0.15. A person should re-label the same 40 patches and 162 blocks.</li>
<li><b>Imagery dates.</b> Wayback latest is December 2025 - April 2026; anything built after that cannot be confirmed yet.</li>
<li><b>DW cannot separate tree cutting from construction.</b> To raise precision above ~0.4 a second sensor is needed (Sentinel-1 radar rises only for hard structures) or a manual check of each candidate.</li>
<li><b>Use for targeting:</b> treat patches as leads, sorted by size; cleared sites are useful early leads because a building usually follows within months.</li>
<li><b>Next:</b> human check, then the same rule on the remaining plain villages, then rolling and hilly villages, where trees and slope will make DW noisier.</li></ul></section>

<section class="pb"><h2><span class="n">8</span>Files</h2>
{table(['File', 'Content'], [
 ['PDF_Reports/7_DW_Pilot/&lt;village&gt;_all_patches.pdf', 'a before/after card for every detected patch'],
 ['PDF_Reports/7_DW_Pilot/DW_Pilot_Map_Plates.pdf', 'overview, six village plates and the evaluation plate'],
 ['dw_pilot/final/patches_all.csv / .geojson', 'every patch: id, village, lon, lat, area, DW values, Wayback dates'],
 ['dw_pilot/OBSERVATIONS.md', 'observation log of every run'],
 ['dw_pilot/calib, run3, eval', 'calibration pixels, patch sample and block labels'],
 ['scripts/s32-s42', 'all code for the pilot']])}
<p class="small muted">Data: Google Dynamic World V1, Copernicus Sentinel-2, Esri World Imagery Wayback. Boundaries: census village layer.</p>
</section></body></html>'''
h = P / 'final/DW_Pilot_Report.html'; h.write_text(doc)
pdf = PD / 'DW_Pilot_Method_Results_Evaluation.pdf'
subprocess.run([CHROME, '--headless=new', '--disable-gpu', '--no-pdf-header-footer', '--virtual-time-budget=15000', f'--print-to-pdf={pdf}', h.as_uri()], check=True, capture_output=True)
print('pdf', pdf)
