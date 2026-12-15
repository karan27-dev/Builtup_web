"""Date every recent target to a month and put it in a recency group (relative to Nov 2026).
Also flags sites that were already bare before Nov 2025 and sites that were cleared long ago with still no building."""
import csv, json, statistics as st, collections, ee
from dr_common import *
init()
dl = 'ernakulam'; OUT = f'{ROOT}/district_run/{dl}'
def fetch(asset):
    import os
    cp = f"{OUT}/cache_{asset.split('/')[-1]}.json"
    if os.path.exists(cp): return json.load(open(cp))
    fc = ee.FeatureCollection(asset); n = fc.size().getInfo(); lst = fc.toList(n); out = []
    for i in range(0, n, 1000): out += ee.FeatureCollection(lst.slice(i, i + 1000)).getInfo()['features']
    json.dump(out, open(cp, 'w')); return out
M = {f['properties']['sid']: f['properties'] for f in fetch(f'{ASSETS}/{dl}_recent_monthly')}
ML = ['202509', '202510', '202511', '202512'] + [f'2026{m:02d}' for m in range(1, 12)]
PRE = ML[:3]
MN = ['', 'Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
lab = lambda m: f'{MN[int(m[4:])]} {m[:4]}' if m else ''
def date_site(p):
    n = [p.get(f'n_{m}') for m in ML]; b = [p.get(f'b_{m}') for m in ML]; v = [p.get(f'v_{m}') for m in ML]
    D = [(bb - nn) if bb is not None and nn is not None else None for bb, nn in zip(b, n)]
    med = lambda xs: st.median([x for x in xs if x is not None]) if any(x is not None for x in xs) else None
    npre, dpre, vpre = med(n[:3]), med(D[:3]), med(v[:3])
    cm = None
    if dpre is not None:
        for i in range(3, len(ML)):
            if D[i] is None or D[i] < dpre + 0.15: continue
            nxt = [x for x in D[i + 1:] if x is not None][:1]          # next clear month must agree (two in a row)
            post = [x for x in D[i:] if x is not None]
            if (not nxt and i == len(ML) - 1) or (nxt and nxt[0] >= dpre + 0.15):
                if sum(x >= dpre + 0.15 for x in post) / len(post) >= 0.7: cm = ML[i]; break
    if cm is None and dpre is not None:              # largest single rise as fallback
        best = max(((D[i] - dpre, ML[i]) for i in range(3, len(ML)) if D[i] is not None), default=(None, None))
        cm = best[1] if best[0] is not None and best[0] > 0.08 else None
    vstep = None
    if cm and vpre is not None:
        k = ML.index(cm); vpost = med(v[k:]); vstep = round(vpost - vpre, 2) if vpost is not None else None
    valid_after = sum(x is not None for x in n[3:])
    return dict(change_month=cm, change_month_label=lab(cm), ndvi_nov2025=round(npre, 3) if npre is not None else None,
                already_bare_before=bool(npre is not None and npre < 0.45), vv_step_after_change=vstep, clear_months_used=valid_after)
T = list(csv.DictReader(open(f'{OUT}/targets_all.csv')))
for t in T:
    if t['source'] != 'recent':
        cm = t['change_month']; t['change_month_label'] = lab(cm) if cm else ''
        for k in ('ndvi_nov2025', 'already_bare_before', 'vv_step_after_change', 'clear_months_used'): t[k] = ''
    else:
        t.update(date_site(M.get(t['site_id'], {})))
    cm = t['change_month']
    if not cm: g = 'undated'
    elif cm >= '202610': g = '1 - last 1-2 months (Oct-Nov 2026)'
    elif cm >= '202607': g = '2 - 3-5 months ago (Jul-Sep 2026)'
    elif cm >= '202512': g = '3 - 6-11 months ago (Dec 2025-Jun 2026)'
    else: g = '4 - before Dec 2025'
    t['recency_group'] = g
    t['status_note'] = ''
    if t['source'] == 'recent' and t['category'] == 'SITE_PREP':
        if t['already_bare_before']: t['status_note'] = 'land was already open before Nov 2025; cleared further, still no building'
        elif g.startswith('3'): t['status_note'] = 'cleared 6+ months ago, still no building'
        elif g.startswith('2'): t['status_note'] = 'cleared 3-5 months ago, no building yet'
        elif g.startswith('1'): t['status_note'] = 'freshly cleared in the last 1-2 months'
w = csv.DictWriter(open(f'{OUT}/targets_all.csv', 'w'), fieldnames=list(T[0])); w.writeheader(); w.writerows(T)
R = [t for t in T if t['source'] == 'recent']
print(collections.Counter((t['category'], t['recency_group'][:1]) for t in R))
print('by month', sorted(collections.Counter(t['change_month'] or '' for t in R).items()))
print('already bare', sum(1 for t in R if t['already_bare_before'] is True), collections.Counter(t['status_note'] for t in R if t['category'] == 'SITE_PREP'))
