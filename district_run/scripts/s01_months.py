"""Steps 2–3: district rainfall (CHIRPS) + Sentinel-2 cloud-free share per calendar month, 2021–2024,
then 'good months' per district and the common good months for all 14 districts."""
import ee, csv, json, collections
from dr_common import *
init()
wait_asset(f'{ASSETS}/kerala_districts')
D = ee.FeatureCollection(f'{ASSETS}/kerala_districts')
CS = ee.ImageCollection('GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED')
CH = ee.ImageCollection('UCSB-CHG/CHIRPS/DAILY')
import os
CACHE = f'{ROOT}/district_run/month_cache.json'
cache = json.load(open(CACHE)) if os.path.exists(CACHE) else {}
from concurrent.futures import ThreadPoolExecutor
def one(ym):
    y, m = ym
    key = f'{y}-{m}'
    if key in cache: return cache[key]
    s = ee.Date.fromYMD(y, m, 1); e = s.advance(1, 'month')
    rain = CH.filterDate(s, e).select('precipitation').sum().rename('rain_mm')
    clear = CS.filterDate(s, e).filterBounds(D.geometry()).map(lambda i: i.select('cs_cdf').gte(0.6)).mean().rename('clear')
    res = None
    for scale in (500, 1000, 2000, 4000):
        try:
            res = rain.addBands(clear).reduceRegions(collection=D, reducer=ee.Reducer.mean(), scale=scale, tileScale=8).getInfo(); break
        except Exception as ex:
            print(y, m, 'retry, scale was', scale, str(ex)[:60], flush=True)
    part = [dict(district=f['properties']['DISTRICT'], year=y, month=m, rain_mm=round(f['properties'].get('rain_mm') or 0, 1),
                 clear_share=round(f['properties'].get('clear') or 0, 3)) for f in res['features']]
    cache[key] = part; json.dump(cache, open(CACHE, 'w')); print(y, m, 'done', flush=True)
    return part
rows = []
with ThreadPoolExecutor(6) as ex:
    for part in ex.map(one, [(y, m) for y in range(2021, 2025) for m in range(1, 13)]): rows += part
out = f'{ROOT}/district_run/statewide_month_check.csv'
w = csv.DictWriter(open(out, 'w'), fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
# good months: rain < 50 mm AND clear >= 0.6 in >= 3 of 4 years
good = collections.defaultdict(int)
for r in rows:
    if r['rain_mm'] < 50 and r['clear_share'] >= 0.6: good[(r['district'], r['month'])] += 1
dists = sorted({r['district'] for r in rows})
table = []
for d in dists:
    table.append({'district': d, **{str(m): good[(d, m)] for m in range(1, 13)}})
w = csv.DictWriter(open(f'{ROOT}/district_run/good_months_by_district.csv', 'w'), fieldnames=['district'] + [str(m) for m in range(1, 13)])
w.writeheader(); w.writerows(table)
common = [m for m in range(1, 13) if all(good[(d, m)] >= 3 for d in dists)]
season_common = [m for m in common if m in (12, 1, 2, 3)]
json.dump({'common_good_months_all_year': common, 'season_months': season_common, 'rule': 'rain<50mm & clear>=0.6 in >=3 of 4 yrs (2021-2024)'},
          open(f'{ROOT}/district_run/common_good_months.json', 'w'), indent=1)
print('COMMON', common, 'SEASON', season_common)
for t in table: print(t)
