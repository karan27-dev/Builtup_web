"""Apply three target categories to ALL 13,900 candidates (accepted + rejected):
  NEW_BUILDING   - lasting loss of greenness plus a hard-surface signal (radar rise or roof/concrete index rise)
  POSSIBLE_ROOF  - weaker hard-surface signal with lasting greenness loss
  SITE_PREP      - land cleared and still bare (no hard-surface signal yet)
Everything else (greenness recovered, crop/wetland context, no lasting change) = OTHER.
Rules are fixed thresholds checked against the visual audit labels; each site also gets a change month and recency."""
import json, csv, math, statistics as st, collections, ee, sys
from dr_common import *
from dr_lib import month_list
init()
dl = 'ernakulam'; OUT = f'{ROOT}/district_run/{dl}'
ML = [f'{y}{m:02d}' for y, m in month_list(2024, 4, 2026, 11)]
PRE = [m for m in ML if m <= '202502']                       # before / during the first season
def fetch(asset):
    import os
    cp = f"{OUT}/cache_{asset.split('/')[-1]}.json"
    if os.path.exists(cp): return json.load(open(cp))
    fc = ee.FeatureCollection(asset); n = fc.size().getInfo(); lst = fc.toList(n); out = []
    for i in range(0, n, 1000): out += ee.FeatureCollection(lst.slice(i, i + 1000)).getInfo()['features']
    json.dump(out, open(cp, 'w')); return out
SER = {f['properties']['sid']: f['properties'] for f in fetch(f'{ASSETS}/{dl}_series_v2')}
OPT = {f['properties']['sid']: f['properties'] for f in fetch(f'{ASSETS}/{dl}_series_opt')}
SITES = {r['site_id']: r for r in csv.DictReader(open(f'{OUT}/sites_all.csv'))}

def ser(p, key):
    return [p.get(f'{key}_{m}') for m in ML]
def med(v):
    v = [x for x in v if x is not None]; return st.median(v) if v else None
def last_valid(v, k=3):
    idx = [i for i, x in enumerate(v) if x is not None]; return [v[i] for i in idx[-k:]], (ML[idx[-1]] if idx else None)

def features(sid):
    p, o = SER.get(sid, {}), OPT.get(sid, {})
    n, vv, P, b, u = ser(p, 'n'), ser(p, 'vv'), ser(p, 'p'), ser(o, 'b'), ser(o, 'u')
    pre = lambda v: med([v[i] for i, m in enumerate(ML) if m in PRE])
    now = lambda v: med(last_valid(v)[0])
    f = dict(ndvi_pre=pre(n), ndvi_now=now(n), vv_pre=pre(vv), vv_now=now(vv), p_pre=pre(P), p_now=now(P),
             bsi_pre=pre(b), bsi_now=now(b), ndbi_pre=pre(u), ndbi_now=now(u), last_optical_month=last_valid(n)[1],
             crop_flood=o.get('crop_flood_share') or 0, water=o.get('water_share') or 0)
    for k in ('ndvi', 'vv', 'p', 'bsi', 'ndbi'):
        a, c = f[f'{k}_pre'], f[f'{k}_now']; f[f'd_{k}'] = (c - a) if a is not None and c is not None else None
    # change month: first month after Feb 2025 when the disturbance index (BSI - NDVI) rises 0.15 above its pre level
    # and stays there in at least 60% of the following valid months; else the month of the largest VV step
    D = [(bb - nn) if bb is not None and nn is not None else None for bb, nn in zip(b, n)]
    dpre = med([D[i] for i, m in enumerate(ML) if m in PRE]); cm = None
    if dpre is not None:
        for i, m in enumerate(ML):
            if m <= '202502' or D[i] is None or D[i] < dpre + 0.15: continue
            post = [x for x in D[i:] if x is not None]
            if post and sum(x >= dpre + 0.15 for x in post) / len(post) >= 0.6: cm = m; break
    f['change_month'] = cm or (SITES[sid]['jump_month'] if SITES[sid]['jump_month'] not in ('', 'None') else None)
    return f

TH = dict(ndvi_drop=-0.12, bsi_rise=0.08, vv_bld=2.0, vv_roof=0.3, ndbi_strong=0.15, crop=0.35, water=0.3, ndvi_bare=0.52, bsi_bare=-0.12)
def classify(f, th=TH):
    """Step 1: a lasting disturbance = greenness down AND bare/built index up, both still true in the latest 3 clear months.
       Step 2: the radar change separates a structure (VV up) from bare cleared land (VV flat or down)."""
    if None in (f['ndvi_pre'], f['ndvi_now'], f['bsi_pre'], f['bsi_now']): return 'OTHER', 'no optical data'
    if f['water'] >= th['water']: return 'OTHER', 'water context'
    if f['crop_flood'] >= th['crop']: return 'OTHER', 'crop / wetland context'
    dist = f['d_ndvi'] <= th['ndvi_drop'] and f['d_bsi'] >= th['bsi_rise']
    if not dist: return 'OTHER', 'no lasting disturbance (recovered or small)'
    dv, du = f['d_vv'] if f['d_vv'] is not None else 0, f['d_ndbi'] or 0
    if dv >= th['vv_bld'] or (dv >= 1.0 and du >= th['ndbi_strong']): return 'NEW_BUILDING', 'cleared + strong radar rise (hard structure)'
    if dv >= th['vv_roof']: return 'POSSIBLE_ROOF', 'cleared + weak radar rise'
    if f['ndvi_now'] <= th['ndvi_bare'] and f['bsi_now'] >= th['bsi_bare']: return 'SITE_PREP', 'cleared and bare, no radar rise yet'
    return 'OTHER', 'disturbed but re-greening / not bare now'

F = {sid: features(sid) for sid in SITES}
# ---- check against the visual audit (rejected sample) and the first look at accepted sites
aud = {r['site_id']: r['label'] for r in csv.DictReader(open(f'{OUT}/rejected_audit/rejected_audit_labels.csv')) if r['label'] != 'OLD'}
vis = {k: {'new building': 'BLD', 'under construction': 'CLR', 'not a building': 'VEG', 'unclear': 'UNC'}[v['label']] for k, v in json.load(open(f'{OUT}/visual_check_claude.json')).items()}
truth = {**aud, **{k: v for k, v in vis.items() if v != 'UNC'}}
POS = {'BLD', 'UNC', 'CLR'}
def score(th):
    tp = fp = fn = tn = 0
    for sid, lab in truth.items():
        c, _ = classify(F[sid], th); pos = c != 'OTHER'; real = lab in POS
        tp += pos and real; fp += pos and not real; fn += (not pos) and real; tn += (not pos) and (not real)
    return tp, fp, fn, tn
tp, fp, fn, tn = score(TH)
print(f'check vs {len(truth)} labelled sites: TP {tp} FP {fp} FN {fn} TN {tn}  precision {tp / max(1, tp + fp):.2f} recall {tp / max(1, tp + fn):.2f}')
conf = collections.Counter((truth[s], classify(F[s])[0]) for s in truth)
for k in sorted(conf): print('  label', k[0], '-> class', k[1], conf[k])

# ---- apply to all
rows = []
for sid, r in SITES.items():
    f = F[sid]; c, why = classify(f)
    cm = f['change_month']
    rec = 'Jun-Nov 2026' if cm and cm >= '202606' else ('Dec 2025-May 2026' if cm and cm >= '202512' else ('Mar-Nov 2025' if cm and cm >= '202503' else 'before Mar 2025 / undated'))
    rows.append(dict(site_id=sid, category=c, reason=why, original_tier=r['tier'], village=r['village'], taluk=r['taluk'], terrain=r['terrain'],
                     lon=r['lon'], lat=r['lat'], area_m2=r['area_m2'], change_month=cm, recency=rec, last_optical_month=f['last_optical_month'],
                     **{k: (round(f[k], 3) if isinstance(f[k], float) else f[k]) for k in ('d_ndvi', 'd_bsi', 'd_ndbi', 'd_vv', 'd_p', 'ndvi_now', 'bsi_now', 'crop_flood')},
                     audit_label=truth.get(sid, '')))
rows.sort(key=lambda x: ({'NEW_BUILDING': 0, 'POSSIBLE_ROOF': 1, 'SITE_PREP': 2, 'OTHER': 3}[x['category']], -(int(x['change_month'] or 0))))
w = csv.DictWriter(open(f'{OUT}/three_categories_all_sites.csv', 'w'), fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
cc = collections.Counter(r['category'] for r in rows); print('ALL', cc)
print('by recency', collections.Counter((r['category'], r['recency']) for r in rows if r['category'] != 'OTHER'))
print('by original tier', collections.Counter((r['category'], r['original_tier']) for r in rows if r['category'] != 'OTHER'))
json.dump(dict(thresholds=TH, check=dict(tp=tp, fp=fp, fn=fn, tn=tn, n=len(truth)), counts=cc), open(f'{OUT}/three_categories_summary.json', 'w'), indent=1)
