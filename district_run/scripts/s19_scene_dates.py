"""For every target site: date AND time (IST) of the latest cloud-free Sentinel-2 scene that shows it (Jul-Nov 2026),
and of the latest clear scene before the change (Oct-Nov 2025 for recent sites, Dec 2024-Feb 2025 for the main set).
Cloud-free = Cloud Score+ cs_cdf >= 0.7 over a 30 m buffer around the site centre."""
import csv, json, sys, datetime, ee
from dr_common import *
init()
dl = 'ernakulam'; OUT = f'{ROOT}/district_run/{dl}'
T = list(csv.DictReader(open(f'{OUT}/targets_all.csv')))
CS = ee.ImageCollection('GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED')
def latest(pts, start, end):
    col = ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED').filterBounds(pts.geometry()).filterDate(start, end).linkCollection(CS, ['cs_cdf'])
    def per_img(img):
        t = img.get('system:time_start')
        r = img.select('cs_cdf').reduceRegions(collection=pts, reducer=ee.Reducer.min(), scale=20)
        return r.filter(ee.Filter.gte('min', 0.7)).map(lambda f: f.set('t', t).setGeometry(None))
    flat = col.map(per_img).flatten()
    grp = flat.reduceColumns(ee.Reducer.max().group(groupField=1, groupName='tid'), ['t', 'tid'])
    return grp
from concurrent.futures import ThreadPoolExecutor
WIN = {'after': ('2026-07-01', '2026-12-01'), 'before_recent': ('2025-10-01', '2025-12-01'), 'before_main': ('2024-12-01', '2025-03-01')}
def job(a):
    tag, i = a
    sub = [t for t in T[i:i + 500] if tag == 'after' or (tag == 'before_recent') == (t['source'] == 'recent')]
    if not sub: return tag, {}
    pts = ee.FeatureCollection([ee.Feature(ee.Geometry.Point([float(t['lon']), float(t['lat'])]).buffer(30), {'tid': t['target_id']}) for t in sub])
    for k in range(3):
        try:
            g = latest(pts, *WIN[tag]).get('groups').getInfo(); return tag, {x['tid']: x['max'] for x in g}
        except Exception as e: err = str(e)[:80]
    print('failed', tag, i, err, flush=True); return tag, {}
res = {k: {} for k in WIN}
with ThreadPoolExecutor(6) as ex:
    for tag, d in ex.map(job, [(tag, i) for tag in WIN for i in range(0, len(T), 500)]): res[tag].update(d)
print({k: len(v) for k, v in res.items()}, flush=True)
IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
fmt = lambda ms: datetime.datetime.fromtimestamp(ms / 1000, IST).strftime('%Y-%m-%d %H:%M IST') if ms else ''
for t in T:
    t['latest_clear_scene'] = fmt(res['after'].get(t['target_id']))
    t['before_clear_scene'] = fmt(res['before_recent' if t['source'] == 'recent' else 'before_main'].get(t['target_id']))
w = csv.DictWriter(open(f'{OUT}/targets_all.csv', 'w'), fieldnames=list(T[0])); w.writeheader(); w.writerows(T)
print('dates added')
