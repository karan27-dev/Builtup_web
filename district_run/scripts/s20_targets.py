"""Build the customer target list: three categories from (a) the main Feb 2025 -> Feb 2026 candidates and
(b) the recent Oct-Nov 2025 -> Oct-Nov 2026 detection. Adds village, change window and a priority."""
import csv, json, math, collections, ee
from dr_common import *
init()
dl = 'ernakulam'; DIST = 'Ernakulam'; OUT = f'{ROOT}/district_run/{dl}'
exec(open(f'{ROOT}/district_run/scripts/s05_classify.py').read().split('# ---------- villages (point in polygon) ----------')[1].split('# ---------- Step 12')[0])
def fetch(asset):
    import os
    cp = f"{OUT}/cache_{asset.split('/')[-1]}.json"
    if os.path.exists(cp): return json.load(open(cp))
    fc = ee.FeatureCollection(asset); n = fc.size().getInfo(); lst = fc.toList(n); out = []
    for i in range(0, n, 1000): out += ee.FeatureCollection(lst.slice(i, i + 1000)).getInfo()['features']
    json.dump(out, open(cp, 'w')); return out
def cat(d_vv, d_ndbi):
    dv = d_vv if d_vv is not None else 0
    if dv >= 2.0 or (dv >= 1.0 and (d_ndbi or 0) >= 0.15): return 'NEW_BUILDING'
    if dv >= 0.3: return 'POSSIBLE_ROOF'
    return 'SITE_PREP'
T = []
# (a) main set
for r in csv.DictReader(open(f'{OUT}/three_categories_all_sites.csv')):
    if r['category'] == 'OTHER': continue
    cm = r['change_month']
    T.append(dict(source='main', category=r['category'], window='Feb 2025 -> Feb 2026', change_month=cm or '',
                  recency=r['recency'], village=r['village'], taluk=r['taluk'], lon=float(r['lon']), lat=float(r['lat']),
                  area_m2=round(float(r['area_m2'])), d_ndvi=r['d_ndvi'], d_bsi=r['d_bsi'], d_vv=r['d_vv'], original_tier=r['original_tier'], site_id=r['site_id']))
# (b) recent set
rec = fetch(f'{ASSETS}/{dl}_recent_sites_v2')
for f in rec:
    p = f['properties']; g = f['geometry']
    ring = g['coordinates'][0] if g['type'] == 'Polygon' else g['coordinates'][0][0]
    lon = sum(x for x, y in ring) / len(ring); lat = sum(y for x, y in ring) / len(ring)
    if (p.get('crop_flood') or 0) >= 0.35: continue
    vp = which_village(lon, lat) or {}
    T.append(dict(source='recent', category=cat(p.get('d_vv'), p.get('d_ndbi')), window='Oct-Nov 2025 -> Oct-Nov 2026', change_month='',
                  recency='Nov 2025 - Nov 2026', village=vp.get('VILLAGE_NAME') or '(town)', taluk=vp.get('SUB_DISTRICT_NAME'),
                  lon=lon, lat=lat, area_m2=round(p.get('area_m2', 0)), d_ndvi=round(p.get('d_ndvi') or 0, 3), d_bsi=round(p.get('d_bsi') or 0, 3),
                  d_vv=round(p['d_vv'], 2) if p.get('d_vv') is not None else '', original_tier='', site_id=f['id']))
# flag recent sites that were already in the main list (within 40 m)
def dist(a, b): return math.hypot((a['lon'] - b['lon']) * 109500, (a['lat'] - b['lat']) * 110500)
main = [t for t in T if t['source'] == 'main']
grid = collections.defaultdict(list)
for t in main: grid[(round(t['lon'], 3), round(t['lat'], 3))].append(t)
for t in T:
    if t['source'] != 'recent': continue
    near = [m for dx in (-0.001, 0, 0.001) for dy in (-0.001, 0, 0.001) for m in grid.get((round(t['lon'] + dx, 3), round(t['lat'] + dy, 3)), [])]
    t['also_in_main'] = any(dist(t, m) < 40 for m in near)
for t in T: t.setdefault('also_in_main', '')
# priority for customer targeting: recent first, buildings first
PR = {('recent', 'NEW_BUILDING'): 1, ('recent', 'POSSIBLE_ROOF'): 2, ('recent', 'SITE_PREP'): 3}
for t in T:
    if t['source'] == 'recent': t['priority'] = PR[(t['source'], t['category'])]
    else: t['priority'] = 4 if t['change_month'] >= '202512' else 5
T.sort(key=lambda t: (t['priority'], {'NEW_BUILDING': 0, 'POSSIBLE_ROOF': 1, 'SITE_PREP': 2}[t['category']], -t['area_m2']))
for i, t in enumerate(T, 1): t['target_id'] = f'T{i:05d}'
keys = ['target_id', 'priority', 'source', 'category', 'window', 'change_month', 'recency', 'village', 'taluk', 'lat', 'lon', 'area_m2',
        'd_ndvi', 'd_bsi', 'd_vv', 'original_tier', 'also_in_main', 'site_id']
w = csv.DictWriter(open(f'{OUT}/targets_all.csv', 'w'), fieldnames=keys); w.writeheader()
for t in T: w.writerow({k: (round(t[k], 6) if k in ('lat', 'lon') else t[k]) for k in keys})
print('targets', len(T), collections.Counter((t['source'], t['category']) for t in T))
print('recent also in main', sum(1 for t in T if t['also_in_main'] is True))
vc = collections.Counter((t['village'], t['category']) for t in T if t['source'] == 'recent')
print('top recent villages', collections.Counter(t['village'] for t in T if t['source'] == 'recent').most_common(10))
