"""Good months per district and sensor, 14 Kerala districts x 12 months x 2021-2025.
  S2 (optical):  rain < 50 mm AND >= 60% of pixels clear (Cloud Score+ cs_cdf >= 0.6)        [team rule, step 2]
  S1 (radar):    >= 2 VV+VH acquisitions per pixel AND rain < 100 mm (wet soil / flooding change VV)
  Dynamic World: >= 3 clear DW observations per pixel in the month (so a monthly mean P is not one look)
A month is GOOD for a district if it passes in >= 4 of the 5 years. Output: month_sensor_check.csv"""
import ee, csv, json, os
from concurrent.futures import ThreadPoolExecutor
from dr_common import *
init()
D = ee.FeatureCollection(f'{ASSETS}/kerala_districts')
CS = ee.ImageCollection('GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED')
CH = ee.ImageCollection('UCSB-CHG/CHIRPS/DAILY')
OLD = json.load(open(f'{ROOT}/district_run/month_cache.json'))
CACHE = f'{ROOT}/district_run/month_sensor_cache.json'
cache = json.load(open(CACHE)) if os.path.exists(CACHE) else {}
def one(ym):
    y, m = ym; key = f'{y}-{m}'
    if key in cache: return cache[key]
    s = ee.Date.fromYMD(y, m, 1); e = s.advance(1, 'month'); g = D.geometry()
    rain = CH.filterDate(s, e).select('precipitation').sum().rename('rain_mm')
    clear = CS.filterDate(s, e).filterBounds(g).map(lambda i: i.select('cs_cdf').gte(0.6)).mean().rename('clear')
    s1 = (ee.ImageCollection('COPERNICUS/S1_GRD').filterBounds(g).filterDate(s, e).filter(ee.Filter.eq('instrumentMode', 'IW'))
          .filter(ee.Filter.listContains('transmitterReceiverPolarisation', 'VV')).filter(ee.Filter.listContains('transmitterReceiverPolarisation', 'VH'))
          .select('VH').count().unmask(0).rename('s1_n'))
    dw = ee.ImageCollection('GOOGLE/DYNAMICWORLD/V1').filterBounds(g).filterDate(s, e).select('label').count().unmask(0).rename('dw_n')
    img = rain.addBands(clear).addBands(s1).addBands(dw)
    for scale in (1000, 2000, 4000):
        try: res = img.reduceRegions(collection=D, reducer=ee.Reducer.mean(), scale=scale, tileScale=8).getInfo(); break
        except Exception as ex: print(key, 'retry', str(ex)[:60], flush=True)
    old = {r['district']: r for r in OLD.get(key, [])}
    part = []
    for f in res['features']:
        p = f['properties']; d = p['DISTRICT']; o = old.get(d)
        part.append(dict(district=d, year=y, month=m,
                         rain_mm=o['rain_mm'] if o else round(p.get('rain_mm') or 0, 1),
                         clear_share=o['clear_share'] if o else round(p.get('clear') or 0, 3),
                         s1_n=round(p.get('s1_n') or 0, 2), dw_n=round(p.get('dw_n') or 0, 2)))
    cache[key] = part; json.dump(cache, open(CACHE, 'w')); print(key, 'done', flush=True)
    return part
rows = []
with ThreadPoolExecutor(6) as ex:
    for part in ex.map(one, [(y, m) for y in range(2021, 2026) for m in range(1, 13)]): rows += part
for r in rows:
    r['s2_ok'] = int(r['rain_mm'] < 50 and r['clear_share'] >= 0.6)
    r['s1_ok'] = int(r['s1_n'] >= 2 and r['rain_mm'] < 100)
    r['dw_ok'] = int(r['dw_n'] >= 3)
    r['all_ok'] = r['s2_ok'] * r['s1_ok'] * r['dw_ok']
out = f'{ROOT}/district_run/month_sensor_check.csv'
w = csv.DictWriter(open(out, 'w'), fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
print('wrote', out, len(rows))
