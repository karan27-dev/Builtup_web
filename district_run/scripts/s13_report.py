"""Methodology & results PDF for one district (English), styled like the Bihar assessment documents.
HTML is rendered to PDF with headless Chrome."""
import csv, json, html, subprocess, collections, datetime
from pathlib import Path
ROOT = Path('/Users/karan/Desktop/Kerala'); DIST = 'Ernakulam'; dl = 'ernakulam'
OUT = ROOT / 'district_run' / dl; DOC = OUT / 'report'; DOC.mkdir(exist_ok=True)
CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
E = html.escape
S = list(csv.DictReader(open(OUT / 'sites_all.csv')))
VR = list(csv.DictReader(open(OUT / 'village_ranking.csv')))
TER = list(csv.DictReader(open(OUT / 'village_terrain.csv')))
GM = list(csv.DictReader(open(ROOT / 'district_run' / 'good_months_by_district.csv')))
FL = json.load(open(OUT / 'sigma_floors.json'))
MODS = json.load(open(OUT / 'modifications.json'))
IM = json.load(open(OUT / 'site_images.json'))
VIS = json.load(open(OUT / 'visual_check_claude.json'))
REC = list(csv.DictReader(open(OUT / 'recall' / 'recall_counts.csv')))
ov = json.load(open(OUT / 'overview_meta.json'))
tc = collections.Counter(s['tier'] for s in S)
ab = [s for s in S if s['tier'] in ('A', 'B')]
ha = sum(float(s['area_m2']) for s in ab) / 1e4
cov = sum(1 for x in IM if x.get('wb_after_covers_change'))
vl = collections.Counter(v['label'] for v in VIS.values())
named = [t for t in TER if t['NAMED'] == '1']
tg = collections.Counter(t['terrain'] for t in named)
towns_ab = sum(1 for s in ab if s['village'] == '(town)')
vab = len({s['village_code'] for s in ab if s['village'] != '(town)'})
seen = sum(int(r['new_buildings_seen_by_eye']) for r in REC)
MN = ['', 'Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']

def table(head, rows, num=()):
    h = ''.join(f'<th class="{"num" if i in num else ""}">{E(x)}</th>' for i, x in enumerate(head))
    b = ''.join('<tr>' + ''.join(f'<td class="{"num" if i in num else ""}">{x}</td>' for i, x in enumerate(r)) + '</tr>' for r in rows)
    return f'<table><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table>'
def fig(src, cap):
    return f'<figure><img src="{src}" style="width:100%"><figcaption>{cap}</figcaption></figure>'

# village tables per terrain group
vt = {}
for g in ('plain', 'rolling', 'hilly'):
    rows = sorted([v for v in VR if v['terrain'] == g], key=lambda v: int(v['rank_in_group']))
    vt[g] = table(['Rank', 'Village', 'Taluk', 'New ha (A+B)', 'A', 'B', 'C', 'Recent share', 'Score'],
                  [[v['rank_in_group'], E(v['village']), E(v['taluk']), f"{float(v['new_ha_AB']):.2f}", v['tierA'], v['tierB'], v['tierC'],
                    f"{float(v['recency_share']) * 100:.0f}%", f"<b>{float(v['score']):.1f}</b>"] for v in rows if float(v['score']) > 0][:10]
                  or [['–', 'No village with an A/B site', '', '', '', '', '', '', '']], num=(0, 3, 4, 5, 6, 7, 8))

css = (Path.home() / 'Desktop/GIS/Bihar_Construction_Assessment/01_Methodology/Bihar_New_Construction_Methodology.html').read_text()
css = css[css.index('<style>') + 7: css.index('</style>')].replace('Bihar New Construction Activity 2021-2026 \\2014  Methodology', f'Kerala New Built-up Detection \\2014  {DIST} \\2014  Method and results')

doc = f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{DIST} New Construction - Method and Results</title><style>{css}
.cover{{background:#0d366b}} img{{max-width:100%}} .steps td:first-child{{width:9mm;font-weight:700;color:var(--blue)}}
.stage{{font-size:8pt;letter-spacing:1.5px;text-transform:uppercase;color:var(--blue);font-weight:700;margin-bottom:1mm}}
</style></head><body>

<div class="cover"><div class="in">
<div class="kicker">Kerala village built-up monitoring · District 1 of 14</div>
<h1>New construction in {DIST}, February 2025 to February 2026</h1>
<div class="sub">How the analysis was done, step by step, and what it found. Rule-based method with no trained model, following the team's final methodology of 2 December 2026.</div>
</div>
<div class="img" style="background-image:url('../maps/03_Latest_Imagery_with_Sites.png');background-color:#fff;top:105mm;bottom:55mm;left:12mm;right:12mm;border-radius:2mm"></div>
<div class="meta"><div><b>Area</b>{DIST} district: 61 villages and 58 towns</div><div><b>Period</b>Feb 2025 vs Feb 2026; monthly radar Apr 2024 to Nov 2026</div><div><b>Prepared</b>{datetime.date.today():%d %B %Y}</div></div>
</div>

<section><h1>Contents</h1><ul class="toc">
<li><span class="n">1</span>Summary</li><li><span class="n">2</span>The method in one picture</li><li><span class="n">3</span>Stage A: set-up (steps 1-4)</li>
<li><span class="n">4</span>Stage B: signals and baseline (steps 5-7)</li><li><span class="n">5</span>Stage C: masks (step 8)</li>
<li><span class="n">6</span>Stage D: change detection (steps 9-11)</li><li><span class="n">7</span>Stage E: cleaning and confidence (steps 12-16)</li>
<li><span class="n">8</span>Stage F: validation and outputs (steps 17-20)</li><li><span class="n">9</span>Results by village</li>
<li><span class="n">10</span>Changes made to the team document</li><li><span class="n">11</span>Limitations and next steps</li><li><span class="n">12</span>Glossary and files</li></ul></section>

<section class="pb"><h2><span class="n">1</span>Summary</h2>
<p class="lead">We compared the February 2025 and February 2026 satellite pictures of every 10 m square in {DIST}, kept only changes that were large, agreed across several sensors and lasted for months, and checked the survivors on dated high-resolution imagery.</p>
<div class="kpis">
<div class="kpi"><div class="v">{tc['A']}</div><div class="l">Tier A sites: lasting radar step plus 4 or more signals</div></div>
<div class="kpi"><div class="v">{tc['B']}</div><div class="l">Tier B sites: 3 signals plus lasting change</div></div>
<div class="kpi"><div class="v">{ha:.1f} ha</div><div class="l">new built area in Tier A + B</div></div>
<div class="kpi"><div class="v">{vab} of 61</div><div class="l">villages with an A/B site (+{towns_ab} sites in towns)</div></div></div>
<h3>Key findings</h3><ul>
<li><b>February is the only usable month.</b> Of all 12 months, only February was dry (&lt; 50 mm rain) and clear (&ge; 60% cloud-free) in at least 3 of 4 years in all 14 Kerala districts.</li>
<li><b>Most raw change is not construction.</b> {len(S):,} candidate sites passed the first test; {tc['-']:,} (98%) were rejected because the change did not last or had no radar step. They were mostly crop cuts, replanting and land clearing.</li>
<li><b>What remains is mostly real.</b> A first visual look at 17 sites found {vl['new building'] + vl['under construction']} real new buildings or construction sites, {vl['not a building']} that were not buildings and {vl['unclear']} that could not be decided.</li>
<li><b>Recall is low.</b> In 8 random 500 m cells, about {seen} new roofs were visible on Esri Wayback imagery, and none of them was detected. The method finds larger new sites well but misses most single houses.</li>
<li><b>High-resolution imagery is often too old to confirm.</b> Only {cov} of {len(IM)} A/B sites have a Wayback image dated after the detected change.</li></ul>
<div class="callout"><b>Status.</b> Tier A and B are candidates until a person checks them (step 16). The 2022&rarr;2023 backtest (step 17) and the 200-site accuracy sample (step 18) have not been run, so no precision figure is claimed in this document.</div>
</section>

<section class="pb"><h2><span class="n">2</span>The method in one picture</h2>
<div class="formula" style="font-size:6.9pt;white-space:pre;overflow:hidden">Stage A  Set-up        villages + terrain  ->  rain/cloud test  ->  February only  ->  composites
Stage B  Signals       6 signals per 10 m pixel  ->  each pixel's normal noise (sigma) from Feb 2021-2024
Stage C  Masks         water, coconut/plantation stands, steep slopes, quarries, existing buildings
Stage D  Detect        z = (Feb 2026 - Feb 2025) / sigma  ->  signal on if z > 3  ->  >= 2 signals  ->  sites >= 400 m2
Stage E  Clean         monthly persistence (radar, NDVI, Dynamic World)  ->  shape  ->  score  ->  Tier A / B / C  ->  image check
Stage F  Validate      backtest (pending)  ->  accuracy sample (pending)  ->  dating  ->  village ranking  ->  maps and files</div>
{table(['Stage', 'What goes in', 'What comes out', f'{DIST} result'], [
 ['A Set-up', '119 polygons, DEM, CHIRPS, Cloud Score+', 'terrain groups, usable months', f"{tg['plain']} plain, {tg['rolling']} rolling, {tg['hilly']} hilly villages; February"],
 ['B Signals', 'Sentinel-1, Sentinel-2, Dynamic World', '6 change signals, sigma per pixel', 'sigma floor per terrain group'],
 ['C Masks', 'JRC water, DW, Open Buildings, DEM', 'pixels to ignore', 'water, plantations, steep, quarry, built'],
 ['D Detect', 'change / sigma', 'candidate sites', f'{len(S):,} sites'],
 ['E Clean', 'monthly series Apr 2024 - Nov 2026', 'tiers', f"A {tc['A']}, B {tc['B']}, C {tc['C']}, rejected {tc['-']:,}"],
 ['F Validate', 'Wayback, random cells', 'ranking, maps, files', '26 villages ranked; recall low']])}
</section>

<section class="pb"><div class="stage">Stage A</div><h2><span class="n">3</span>Set-up (steps 1-4)</h2>
<h3>Step 1. Village boundaries and terrain</h3>
<p>The census village layer gives {DIST} 119 polygons: 61 named villages (the scope of the study) and 58 unnamed polygons, which are towns. Towns are processed too and reported separately. For every polygon we took the median slope from the Copernicus 30 m elevation model and placed it in a terrain group, because radar and optical signals behave differently on slopes. Every later threshold and the ranking are applied within the group.</p>
{table(['Group', 'Median slope', 'Named villages'], [['Plain', '&lt; 5&deg;', tg['plain']], ['Rolling', '5-10&deg;', tg['rolling']], ['Hilly', '&ge; 10&deg;', tg['hilly']]], num=(2,))}
<p class="small muted">The team document left the 5-10&deg; case open. Because 45 of 61 villages fall there, they form their own group.</p>
<h3>Step 2. Rain and cloud test for every district and month</h3>
<p>For each of the 14 districts and each month of 2021-2024 we computed the total rainfall from CHIRPS daily data and the share of Sentinel-2 pixels that were cloud-free (Cloud Score+ cs_cdf &ge; 0.6). A month is <b>good</b> for a district if, in at least 3 of the 4 years, rain was below 50 mm and at least 60% of pixels were clear.</p>
<h3>Step 3. Common good months</h3>
<p>Only months that are good in <b>all</b> 14 districts are used, so every village in Kerala is compared over the same months. Only <b>February</b> passed. January failed in Idukki, Kozhikode and Malappuram; March failed in most southern districts because of pre-monsoon rain; December failed almost everywhere because of north-east monsoon rain.</p>
<h3>Step 4. Composites</h3>
<p>For every year 2021-2026 we made a February median image from Sentinel-2 (cloud-masked), Dynamic World and Sentinel-1 radar. For February 2025 and February 2026 this used 34 Sentinel-2 scenes each, dated 1-26 February. We also made monthly images from April 2024 to November 2026: radar for every month, optical for the clear months.</p>
{fig('../maps/04_Terrain_and_Month_Selection.png', '<b>Figure 1.</b> Left: terrain group of each village. Right: number of baseline years in which each month passed the rain and cloud test, for all 14 districts. February (red box) is the only month that passes everywhere.')}
</section>

<section class="pb"><div class="stage">Stage B</div><h2><span class="n">4</span>Signals and baseline (steps 5-7)</h2>
<h3>Step 5. Six change signals per 10 m pixel</h3>
{table(['Signal', 'Source', 'What it measures', 'On new construction'], [
 ['P', 'Dynamic World', 'probability the pixel is built-up', 'rises'],
 ['VV', 'Sentinel-1 radar', 'echo from hard surfaces; a wall and the ground form a corner reflector (double bounce)', 'rises'],
 ['VV - VH', 'Sentinel-1 radar', 'building-like versus vegetation-like echo', 'rises'],
 ['NDVI', 'Sentinel-2', 'greenness', 'falls'],
 ['BSI', 'Sentinel-2', 'bare soil (cleared or excavated land)', 'rises'],
 ['NDBI', 'Sentinel-2', 'roofs and concrete', 'rises']])}
<p>Only the descending Sentinel-1 orbit covers {DIST}. Radar pixels in layover or shadow on steep slopes facing or away from the satellite were removed from the two radar signals.</p>
<h3>Step 6. Each pixel's normal noise</h3>
<p>Pixels change a little every year even when nothing is built (sun angle, soil moisture, radar speckle). We measured this for every pixel from the four baseline Februaries:</p>
<div class="formula">sigma = standard deviation of (Feb2022 - Feb2021, Feb2023 - Feb2022, Feb2024 - Feb2023)
sigma used = max(sigma, sigma floor)      sigma floor = 25th percentile of sigma in the pixel's terrain group</div>
<p>Three differences give an unstable estimate, so the floor stops a very quiet pixel from producing an enormous z-score. Floors used (plain group): VV {FL['0']['vv']:.2f} dB, VV-VH {FL['0']['ratio']:.2f} dB, NDVI {FL['0']['ndvi']:.3f}, BSI {FL['0']['bsi']:.3f}, NDBI {FL['0']['ndbi']:.3f}, DW {FL['0']['p']:.4f}.</p>
<h3>Step 7. What already existed, and what is unstable</h3>
<ul><li><b>Already built:</b> pixels where Dynamic World P &ge; 0.5 in at least 75% of the months of 2023-2024, plus Google Open Buildings v3 footprints (confidence &ge; 0.75). These cannot be "new".</li>
<li><b>Seasonally unstable:</b> pixels that jumped and returned to normal within 3 months at least twice in Dec 2020 - Mar 2024 (a VV rise &ge; 3 dB, a DW rise &ge; 0.25 or an NDVI fall &ge; 0.2). Typical causes are paddy flooding, harvests and palm-frond cutting. They are kept but need a stricter test in step 9.</li></ul>
</section>

<section><div class="stage">Stage C</div><h2><span class="n">5</span>Masks (step 8)</h2>
<p>These areas were removed before any change was searched for:</p>
{table(['Mask', 'Rule'], [
 ['Water', 'JRC Global Surface Water occurrence &ge; 50%, or Dynamic World water in most baseline months. Seasonally flooded paddy is not masked; persistence deals with it.'],
 ['Coconut and plantations', 'Dynamic World trees &ge; 0.6, NDVI &ge; 0.6 and VH &ge; -15 dB in every baseline year, in stands of &ge; 1 ha. Small homestead groves are kept because Kerala houses sit under them.'],
 ['Steep slopes', 'slope &gt; 30&deg;'],
 ['Quarries and mines', 'ground that stayed bare (DW bare &ge; 0.4) through the whole baseline; the OpenStreetMap server was unavailable'],
 ['Existing buildings', 'step 7']])}
</section>

<section class="pb"><div class="stage">Stage D</div><h2><span class="n">6</span>Change detection (steps 9-11)</h2>
<h3>Step 9. Noise test</h3>
<div class="formula">z = (Feb 2026 value - Feb 2025 value) / sigma          (sign flipped for NDVI, so a fall counts as positive)
signal ON  if  z &gt; 3   (z &gt; 4 on seasonally unstable pixels)
          and the raw change is at least: DW 0.10 | VV 1.5 dB | VV-VH 1.5 dB | NDVI 0.10 | BSI 0.05 | NDBI 0.05</div>
<p>If changes were pure noise with a bell-shaped spread, z &gt; 3 would happen about 1 time in 1,000. The minimum raw change was added because the Dynamic World floor came out at only about 0.01: without it, a meaningless 0.03 wobble would count as a signal.</p>
<h3>Step 10. Vote</h3><p>Pixels where at least 2 of the 6 signals are on are kept.</p>
<h3>Step 11. Sites</h3><p>Touching kept pixels (8-connected) are joined into sites. Sites smaller than 4 pixels (400 m&sup2;, about one house plot) are dropped. Result: <b>{len(S):,} candidate sites</b>.</p>
<div class="callout v"><b>Worked example.</b> A pixel whose February VV was -7.5, -7.1, -8.0 and -7.4 dB in 2021-2024 has a small sigma (about 0.6 dB, floored to {FL['0']['vv']:.2f} dB). If it reads -7.4 dB in 2025 and -2.9 dB in 2026, the change is +4.5 dB, z = 4.5 / {FL['0']['vv']:.2f} = {4.5 / FL['0']['vv']:.1f}, and the change exceeds 1.5 dB, so the VV signal is on.</div>
</section>

<section class="pb"><div class="stage">Stage E</div><h2><span class="n">7</span>Cleaning and confidence (steps 12-16)</h2>
<h3>Step 12. Persistence: does the change last?</h3>
<p>For every site we read the monthly series from April 2024 to November 2026. A building does not go away; a crop, a cut or a flood does.</p>
<ul><li><b>Radar:</b> find the month of the largest step up in VV. After it, VV must stay at least 2 sigma above its earlier level for 3 or more months in a row and in at least 80% of the months.</li>
<li><b>Greenness:</b> if NDVI fell, it must not recover to its earlier level. Recovery means a crop cut or replanting.</li>
<li><b>Dynamic World:</b> where the DW signal agreed, P must stay &ge; 0.3 in 80% of months and never drop below 0.2 for two clear months in a row.</li></ul>
<h3>Step 13. Shape</h3><p>Long thin sites (length/width &gt; 4 and width &lt; 15 m) are roads and are rejected. Sites over 1 ha go to a review list.</p>
<h3>Step 14. Site score</h3><div class="formula">score = mean votes x share of pixels that agree x months persisted (capped at 6)</div>
<h3>Step 15. Tiers</h3>
{table(['Tier', 'Rule', 'Meaning', DIST], [
 ['<b style="color:#d62728">A</b>', 'lasting radar step + at least 4 signals agree', 'a new hard structure, highest confidence', tc['A']],
 ['<b style="color:#f28e2b">B</b>', '3 signals agree + change lasts', 'likely new structure or active site; check on imagery', tc['B']],
 ['<b style="color:#4e79a7">C</b>', '2 signals agree', 'weak lead; recheck next season', tc['C']],
 ['rejected', 'change did not last, or road-like shape', 'crop cut, replanting, clearing, noise', f"{tc['-']:,}"]], num=(3,))}
<p class="small muted">A signal agrees at site level when at least half of the site's pixels pass it.</p>
{fig('../maps/02_Candidates_vs_Kept_1km.png', f'<b>Figure 2.</b> Left: where the {tc["-"]:,} rejected candidates were, summed on a 1 km grid. Right: the {tc["A"] + tc["B"] + tc["C"]} sites kept as Tier A, B or C.')}
<h3>Step 16. Checking on dated imagery</h3>
<p>For every A/B site we produced four dated images: Esri Wayback (0.3 m) before (the latest capture before December 2024) and after (the newest capture), and the clearest single Sentinel-2 scene before and after. If the newest Wayback capture is older than the detected change month, the site cannot be confirmed on Wayback and is flagged. This applies to {len(IM) - cov} of the {len(IM)} sites.</p>
<p>A first visual look at 17 sites (all 11 Tier A and 6 Tier B): {vl['new building']} new building, {vl['under construction']} under construction, {vl['not a building']} not a building, {vl['unclear']} unclear. This look is not a substitute for the team's human check.</p>
{fig('../maps/05_Site_Evidence_01.png', '<b>Figure 3.</b> Evidence page for the first five Tier A sites. Each row shows Wayback before/after and Sentinel-2 before/after, with the capture date above every image. All 67 A/B sites are in the map plates PDF.')}
</section>

<section class="pb"><div class="stage">Stage F</div><h2><span class="n">8</span>Validation and outputs (steps 17-20)</h2>
<h3>Step 17. Backtest on 2022 &rarr; 2023</h3><p><span class="tag">Not run yet</span> The same steps should be run on February 2022 vs February 2023, with seasons 2019-2021 as baseline, and checked against Wayback. If Tier A precision is below 95%, the rules are tightened (for example z &gt; 3.5 or 5 signals) and rerun.</p>
<h3>Step 18. Accuracy</h3><p><span class="tag">Precision sample not run</span> A random 200 sites per tier is needed for precision with a 95% confidence interval.</p>
<p><b>Recall spot check (done, small).</b> 16 random 500 m cells were drawn inside the district. For the 8 cells on settled land we counted new roofs between Wayback captures of early 2024 and Dec 2025 - Apr 2026 and overlaid our sites:</p>
{table(['Cell', 'Area', 'Before', 'After', 'New roofs seen', 'Our sites in cell'], [[r['cell'], E(r['village']), r['before'], r['after'], r['new_buildings_seen_by_eye'], r['our_sites_in_cell']] for r in REC], num=(4, 5))}
<div class="callout v"><b>Reading.</b> About {seen} new roofs, 0 detected. The Wayback window (about 2 years) is longer than our one-year window, so some of those roofs were built before February 2025 and could not be found by design. Even so, recall for single houses is clearly very low. Three causes: a typical house (100-200 m&sup2;) is below the 400 m&sup2; minimum site; infill next to existing roofs falls inside the "already built" mask; and the radar persistence rule rejects most changes.</div>
<h3>Step 19. Dating</h3><p>Each site is dated by the month of its radar step (or the NDVI or DW step where radar is not available).</p>
<h3>Step 20. Village ranking and delivery</h3>
<div class="formula">for each village: new A+B hectares, number of A+B sites, recency (share of A+B sites dated Jun-Nov 2026)
each turned into a percentile within its terrain group (0 if the value is 0)
village score = average of the three percentiles</div>
{fig('../maps/01_District_Sheet_Village_Score.png', '<b>Figure 4.</b> District sheet: village score within terrain group, A/B/C sites, top five villages (red rings), A/B sites by month of change, and key facts.')}
</section>

<section class="pb"><h2><span class="n">9</span>Results by village</h2>
<p>Only villages with at least one A/B site are listed. Scores compare villages within the same terrain group only.</p>
<h3>Rolling villages (5-10&deg;)</h3>{vt['rolling']}
<h3>Plain villages (&lt; 5&deg;)</h3>{vt['plain']}
<h3>Hilly villages (&ge; 10&deg;)</h3>{vt['hilly']}
{fig('../maps/03_Latest_Imagery_with_Sites.png', '<b>Figure 5.</b> All sites on the latest Esri Wayback release (18 Nov 2026). Capture dates vary by place; the chart shows the capture month at each village centre.')}
</section>

<section class="pb"><h2><span class="n">10</span>Changes made to the team document</h2>
{table(['', 'Change', 'Why'], [[f'M{i + 1}', E(m['t'].split('·', 1)[-1].strip()), E(m['d'])] for i, m in enumerate(MODS)])}
<h2 style="margin-top:8mm"><span class="n">11</span>Limitations and next steps</h2><ul>
<li><b>Recall.</b> The method is tuned for precision and finds larger new sites. Counting every new house needs high-resolution building detection on 0.3 m imagery, which lies outside a no-model method.</li>
<li><b>One month per year.</b> February-only composites have fewer scenes, so noise is higher than with a longer season.</li>
<li><b>Imagery age.</b> Many Wayback captures predate the change, so a newer image or a field visit is needed for those sites.</li>
<li><b>Descending radar only.</b> Hilly sites in layover or shadow cannot reach Tier A.</li>
<li><b>Student Earth Engine project.</b> The run used a noncommercial project; client deliverables must be rerun on the company project.</li></ul>
<h3>Next steps</h3><ol><li>Human check of all 67 A/B sites on Wayback.</li><li>Backtest 2022 &rarr; 2023 and tune the radar persistence threshold.</li><li>200-site precision sample per tier and a 100-cell recall sample.</li><li>Decide whether the target is every new house or larger developments, then run the other 13 districts.</li></ol>
</section>

<section class="pb"><h2><span class="n">12</span>Glossary and files</h2>
{table(['Term', 'Meaning'], [
 ['Pixel', 'one 10 m x 10 m square of the satellite image'], ['Season', 'the February composite of a year'],
 ['Baseline', 'Februaries 2021-2024, used to learn each pixel\'s normal behaviour'], ['sigma', 'a pixel\'s normal year-to-year variation'],
 ['z-score', 'change divided by sigma; z &gt; 3 means the change is very unusual'], ['Persistence', 'the change lasts for months, as a building does'],
 ['Double bounce', 'radar echo returned by a wall and the ground acting as a corner reflector'], ['Site', 'a group of touching changed pixels, at least 400 m&sup2;'],
 ['Tier', 'confidence level A (high), B (medium), C (low)'], ['Wayback', 'Esri archive of dated 0.3-0.5 m imagery'],
 ['Precision', 'of the sites we called new, the share that really are'], ['Recall', 'of all real new buildings, the share we found']])}
{table(['File', 'Content'], [
 ['sites_all.csv / .geojson', 'all 13,900 candidates with tier, signals, z-scores, persistence checks, change month'],
 ['village_ranking.csv', 'ranking within plain / rolling / hilly'], ['gis/', 'Tier A/B/C sites (GeoJSON, KML), ranked village polygons'],
 ['maps/Ernakulam_Map_Plates.pdf', 'map plates and site evidence for all 67 A/B sites'], ['images/sites/', 'dated before/after images per site'],
 ['rasters/', '10 m GeoTIFF tiles: Feb 2025 and Feb 2026 true colour, change bands, masks'],
 ['../statewide_month_check.csv', 'rain and cloud test, 14 districts x 48 months'], ['../scripts/', 'all code, run in order s00-s13']])}
<p class="small muted">Data: Google Dynamic World V1, Copernicus Sentinel-1/-2, CHIRPS, Copernicus DEM GLO-30, JRC GSW 1.4, Google Open Buildings v3, Esri World Imagery Wayback. Boundaries: census village layer.</p>
</section></body></html>'''
h = DOC / f'{DIST}_Method_and_Results.html'; h.write_text(doc)
pdf = DOC / f'{DIST}_Method_and_Results.pdf'
subprocess.run([CHROME, '--headless=new', '--disable-gpu', '--no-pdf-header-footer', '--virtual-time-budget=10000',
                f'--print-to-pdf={pdf}', h.as_uri()], check=True, capture_output=True)
print('pdf', pdf)
