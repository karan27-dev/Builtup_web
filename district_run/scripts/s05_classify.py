"""Steps 12–15, 19–20: persistence, shape, site score, tiers, dating, village assignment and ranking.
Reads the site + series assets, writes CSV/GeoJSON into district_run/<district>/."""
import sys, json, math, csv, statistics as st, ee
from dr_common import *
from dr_lib import SIG, month_list
init()
DIST = sys.argv[1] if len(sys.argv) > 1 else 'Ernakulam'
dl = DIST.lower(); OUT = f'{ROOT}/district_run/{dl}'
AGREE = 0.5          # a signal "agrees" at site level when ≥ 50% of the site's pixels pass it
ML = [f'{y}{m:02d}' for y, m in month_list(2024, 4, 2026, 11)]
RECENT = set(ML[-6:])  # Jun–Nov 2026 = last 6 months

def fetch(asset):
    import os
    cp = f"{OUT}/cache_{asset.split('/')[-1]}.json"
    if os.path.exists(cp): return json.load(open(cp))
    fc = ee.FeatureCollection(asset); n = fc.size().getInfo(); out = []
    lst = fc.toList(n)
    for i in range(0, n, 1000):
        out += ee.FeatureCollection(lst.slice(i, i + 1000)).getInfo()['features']
        print('fetched', len(out), flush=True)
    json.dump(out, open(cp, 'w'))
    return out

sites = fetch(f'{ASSETS}/{dl}_sites_v2')
series = {f['properties']['sid']: f['properties'] for f in fetch(f'{ASSETS}/{dl}_series_v2')}
for i, f in enumerate(sites):
    f['properties']['sid'] = f['id'] if 'id' in f else str(i)
print('sites', len(sites), 'series', len(series))

# ---------- geometry helpers ----------
def rings(geom):
    if geom['type'] == 'Polygon': return [geom['coordinates'][0]]
    if geom['type'] == 'MultiPolygon': return [p[0] for p in geom['coordinates']]
    return []
def to_m(lon, lat, lat0):
    return (lon * 111320 * math.cos(math.radians(lat0)), lat * 110540)
def hull(pts):
    pts = sorted(set(pts))
    if len(pts) < 3: return pts
    def cross(o, a, b): return (a[0]-o[0])*(b[1]-o[1]) - (a[1]-o[1])*(b[0]-o[0])
    lo, up = [], []
    for p in pts:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0: lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(up) >= 2 and cross(up[-2], up[-1], p) <= 0: up.pop()
        up.append(p)
    return lo[:-1] + up[:-1]
def min_rect(pts):
    """Minimum-area oriented rectangle → (length, width) in metres (rotating calipers on the hull)."""
    h = hull(pts)
    if len(h) < 3: return (10, 10)
    best = None
    for i in range(len(h)):
        a, b = h[i], h[(i + 1) % len(h)]
        ang = math.atan2(b[1]-a[1], b[0]-a[0]); c, s = math.cos(-ang), math.sin(-ang)
        xs = [p[0]*c - p[1]*s for p in h]; ys = [p[0]*s + p[1]*c for p in h]
        L, W = max(xs) - min(xs), max(ys) - min(ys)
        if best is None or L*W < best[0]*best[1]: best = (max(L, W), min(L, W))
    return (best[0] + 10, best[1] + 10)   # + one pixel (outline runs through pixel edges/centres)

# ---------- villages (point in polygon) ----------
vill = [f for f in json.load(open(f'{ROOT}/kerala_villages.geojson'))['features'] if f['properties']['DISTRICT_NAME'] == DIST]
terrain = {int(r['VILLAGE_CODE']): r for r in csv.DictReader(open(f'{OUT}/village_terrain.csv'))}
def pip(x, y, ring):
    ins = False; j = len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i]; xj, yj = ring[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi + 1e-15) + xi: ins = not ins
        j = i
    return ins
def which_village(lon, lat):
    for f in vill:
        g = f['geometry']; polys = g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]
        for poly in polys:
            if pip(lon, lat, poly[0]) and not any(pip(lon, lat, h) for h in poly[1:]): return f['properties']
    return None

# ---------- Step 12: persistence ----------
def step_jump(v, min_side=2):
    idx = [i for i, x in enumerate(v) if x is not None]
    best = None
    for k in range(min_side, len(v) - min_side + 1):
        pre = [v[i] for i in idx if i < k]; post = [v[i] for i in idx if i >= k]
        if len(pre) < min_side or len(post) < min_side: continue
        d = st.mean(post) - st.mean(pre)
        if best is None or d > best[1]: best = (k, d, st.mean(pre))
    return best

def persistence(p, s):
    vv = [s.get(f'vv_{m}') for m in ML]; pp = [s.get(f'p_{m}') for m in ML]; nd = [s.get(f'n_{m}') for m in ML]
    out = {'radar_check': None, 'ndvi_check': None, 'dw_check': None, 'jump_month': None, 'months_persisted': 0}
    sig_vv = max(p.get('sd_vv') or 1.0, 0.5)
    radar_ok = (p.get('radar_ok') or 0) >= 0.5
    if radar_ok and sum(x is not None for x in vv) >= 8:
        j = step_jump(vv)
        if j:
            k, d, pre = j; post = vv[k:]
            above = [x is not None and x >= pre + 2 * sig_vv for x in post]
            run = best = 0
            for a in above:
                run = run + 1 if a else 0; best = max(best, run)
            frac = sum(above) / max(1, sum(x is not None for x in post))
            out['radar_check'] = best >= 3 and frac >= 0.8
            out['jump_month'] = ML[k]; out['radar_step_db'] = round(d, 2)
            out['months_persisted'] = sum(above)
    # greenness: only meaningful if NDVI actually fell
    jn = step_jump([-x if x is not None else None for x in nd])
    if jn and jn[1] > 0.10:
        k = ML.index(out['jump_month']) if out['jump_month'] else jn[0]
        pre = [x for x in nd[:k] if x is not None]; post = [x for x in nd[k:] if x is not None]
        if len(pre) >= 1 and len(post) >= 1:
            out['ndvi_check'] = st.mean(post[-3:]) < st.mean(pre) - 0.05
        if not out['jump_month']: out['jump_month'] = ML[jn[0]]
    # Dynamic World: applied only where the DW signal is one of the agreeing signals (modification M2)
    if (p.get('pass_p') or 0) >= AGREE:
        jp = step_jump(pp)
        if jp:
            k = jp[0]; post = [x for x in pp[k:] if x is not None]
            ok80 = len(post) > 0 and sum(x >= 0.3 for x in post) / len(post) >= 0.8
            low2 = any(post[i] < 0.2 and post[i + 1] < 0.2 for i in range(len(post) - 1))
            out['dw_check'] = ok80 and not low2
            if not out['jump_month']: out['jump_month'] = ML[k]
            if not out['months_persisted']: out['months_persisted'] = sum(x >= 0.3 for x in post)
    checks = [c for c in (out['radar_check'], out['ndvi_check'], out['dw_check']) if c is not None]
    out['persistent'] = bool(checks) and all(checks)
    return out

rows, gj = [], []
for f in sites:
    p = f['properties']; s = series.get(p['sid'], {})
    pts = []
    rs = rings(f['geometry'])
    if not rs: continue
    allp = [pt for r in rs for pt in r]
    lat0 = st.mean(q[1] for q in allp); lon0 = st.mean(q[0] for q in allp)
    L, W = min_rect([to_m(x, y, lat0) for x, y in allp])
    agree = [x for x in SIG if (p.get(f'pass_{x}') or 0) >= AGREE]
    n_agree = len(agree)
    per = persistence(p, s)
    radar_agree = any(x in agree for x in ('vv', 'ratio'))
    shape = 'road' if (L / max(W, 1) > 4 and W < 15) else ('large_block' if p['area_m2'] > 10000 else 'ok')
    if shape == 'road': tier, status = '-', 'rejected: road-like shape'
    elif not per['persistent'] and n_agree >= 2: tier, status = '-', 'rejected: change did not persist'
    elif radar_agree and per['radar_check'] and n_agree >= 4 and per['persistent']: tier, status = 'A', 'candidate'
    elif n_agree >= 3 and per['persistent']: tier, status = 'B', 'candidate'
    elif n_agree >= 2: tier, status = 'C', 'lead'
    else: tier, status = 'C', 'lead (weak: <2 signals agree at site level)'
    if shape == 'large_block' and tier in ('A', 'B'): status = 'review: large block > 1 ha'
    agree_share = st.mean([p.get(f'pass_{x}') or 0 for x in agree]) if agree else 0
    score = (p.get('votes') or 0) * agree_share * min(per['months_persisted'], 6)
    vp = which_village(lon0, lat0) or {}
    code = int(vp['VILLAGE_CODE']) if vp.get('VILLAGE_CODE') else None
    r = dict(site_id=p['sid'], tier=tier, status=status, village_code=code, village=vp.get('VILLAGE_NAME') or '(town)',
             taluk=vp.get('SUB_DISTRICT_NAME'), terrain=(terrain[code]['terrain'] if code in terrain else ''),
             lon=round(lon0, 6), lat=round(lat0, 6), area_m2=round(p['area_m2']), length_m=round(L), width_m=round(W),
             n_agree=n_agree, agreeing=' '.join(agree), mean_votes=round(p.get('votes') or 0, 2), agree_share=round(agree_share, 2),
             score=round(score, 2), jump_month=per['jump_month'], months_persisted=per['months_persisted'],
             radar_check=per['radar_check'], ndvi_check=per['ndvi_check'], dw_check=per['dw_check'],
             radar_step_db=per.get('radar_step_db'), unstable_share=round(p.get('unstable') or 0, 2),
             radar_ok_share=round(p.get('radar_ok') or 0, 2),
             **{f'z_{x}': round(p.get(f'z_{x}'), 2) if p.get(f'z_{x}') is not None else None for x in SIG},
             **{f'pass_{x}': round(p.get(f'pass_{x}') or 0, 2) for x in SIG},
             dw_p_2025=round(p.get('p25') or 0, 3), dw_p_2026=round(p.get('p26') or 0, 3),
             ndvi_2025=round(p.get('ndvi25') or 0, 3), ndvi_2026=round(p.get('ndvi26') or 0, 3))
    rows.append(r)
    gj.append({'type': 'Feature', 'geometry': f['geometry'], 'properties': r})
    pass

rows.sort(key=lambda r: ({'A': 0, 'B': 1, 'C': 2}.get(r['tier'], 3), -r['score']))
w = csv.DictWriter(open(f'{OUT}/sites_all.csv', 'w'), fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
json.dump({'type': 'FeatureCollection', 'features': gj}, open(f'{OUT}/sites_all.geojson', 'w'))
# monthly series for kept A/B sites (for charts)
ser = {r['site_id']: {k: v for k, v in series[r['site_id']].items() if k[:2] in ('vv', 'p_', 'n_')}
       for r in rows if r['tier'] in ('A', 'B') and r['site_id'] in series}
json.dump(ser, open(f'{OUT}/series_AB.json', 'w'))

# ---------- Step 20: village ranking (A+B candidates; human check pending) ----------
import collections
agg = collections.defaultdict(lambda: dict(ha=0, n=0, recent=0, A=0, B=0, C=0))
for r in rows:
    if r['village_code'] is None: continue
    a = agg[r['village_code']]
    if r['tier'] in ('A', 'B') and not r['status'].startswith('review'):
        a['ha'] += r['area_m2'] / 1e4; a['n'] += 1; a['recent'] += r['jump_month'] in RECENT
    if r['tier'] in ('A', 'B', 'C'): a[r['tier']] += 1
vrows = []
for code, t in terrain.items():
    if t['NAMED'] in ('1', 1):
        a = agg[code]
        vrows.append(dict(village_code=code, village=t['VILLAGE_NAME'], taluk=t['TALUK'], terrain=t['terrain'],
                          slope_deg=round(float(t['slope']), 1), area_km2=round(float(t['AREA_KM2']), 2),
                          new_ha_AB=round(a['ha'], 2), sites_AB=a['n'], recency_share=round(a['recent'] / a['n'], 2) if a['n'] else 0,
                          tierA=a['A'], tierB=a['B'], tierC=a['C']))
def pct(vals, x):
    if x <= 0: return 0.0
    return 100 * (sum(v < x for v in vals) + 0.5 * sum(v == x for v in vals)) / len(vals)
for g in ('plain', 'rolling', 'hilly'):
    grp = [v for v in vrows if v['terrain'] == g]
    for key in ('new_ha_AB', 'sites_AB', 'recency_share'):
        vals = [v[key] for v in grp]
        for v in grp: v[f'pct_{key}'] = round(pct(vals, v[key]), 1)
    for v in grp: v['score'] = round((v['pct_new_ha_AB'] + v['pct_sites_AB'] + v['pct_recency_share']) / 3, 1)
    for i, v in enumerate(sorted(grp, key=lambda v: (-v['score'], -v['new_ha_AB']))): v['rank_in_group'] = i + 1
vrows.sort(key=lambda v: ({'plain': 0, 'rolling': 1, 'hilly': 2}[v['terrain']], v['rank_in_group']))
w = csv.DictWriter(open(f'{OUT}/village_ranking.csv', 'w'), fieldnames=list(vrows[0])); w.writeheader(); w.writerows(vrows)
# towns (outside the 1,018-village scope) — reported separately
trows = collections.Counter()
for r in rows:
    if r['tier'] in ('A', 'B') and r['village'] == '(town)': trows['sites'] += 1
print('tiers', collections.Counter(r['tier'] for r in rows), 'status', collections.Counter(r['status'] for r in rows))
print('town A/B sites', trows)
for v in vrows[:10]: print(v)
