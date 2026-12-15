"""Plain town groups P1-P4 (6 Ernakulam plain census-town units each), set by env GROUP. Step 1 of the pipeline (DW run-3 rule -> candidate patches >= 4 px) and the
per-patch features used by the precision model (same definitions as s46 + s47).
Output: dw_pilot/batch2/patches.geojson, batch2/features.csv"""
import ee, csv, json, os, math
from dr_common import *
init()
import s36_run3 as R3
_gj = json.load(open(f'{ROOT}/kerala_villages.geojson'))
_P = {627975, 803285, 627976, 803286, 627972, 627971, 627983, 627990, 627989, 627987, 627988, 803287,
      628017, 803289, 628016, 803290, 628008, 628015, 627956, 627960, 803284, 627958, 628001, 627999}
R3.V = ee.FeatureCollection([ee.Feature(ee.Geometry(f['geometry']), {'VILLAGE_CODE': int(f['properties']['VILLAGE_CODE'])})
                             for f in _gj['features'] if int(f['properties']['VILLAGE_CODE']) in _P])
D = f'{ROOT}/district_run/ernakulam/dw_pilot'; GRP = os.environ['GROUP']; O = f'{D}/plain_groups/{GRP}'; os.makedirs(O, exist_ok=True)
def _g(codes, tal): return {c: (f'{tal} town {c}', f'{tal[:2].upper()}{str(c)[-3:]}') for c in codes}
GROUPS = {'P1': _g([627975, 803285, 627976, 803286, 627972, 627971], 'Aluva'),
          'P2': _g([627983, 627990, 627989, 627987, 627988, 803287], 'Paravur'),
          'P3': _g([628017, 803289, 628016, 803290, 628008, 628015], 'Kanayannur'),
          'P4': {**_g([627956, 627960, 803284, 627958], 'Kunnathunad'), **_g([628001, 627999], 'Kochi')}}
VIL = GROUPS[GRP]
feats, counts = [], []
for code, (name, ab) in VIL.items():
    g, conf, pend, drift, st, pf = R3.run(code)
    ps = sorted([p for p in pf if p['properties']['count'] >= 4], key=lambda p: -p['properties']['count'])
    counts.append(dict(village=name, patches=len(ps), **{k: round(v) for k, v in st.items()}))
    for i, p in enumerate(ps, 1):
        pr = p['properties']
        feats.append({'type': 'Feature', 'geometry': p['geometry'], 'properties': dict(
            id=f'{ab}-{i:03d}', village=name, area_m2=pr['count'] * 100, base_2025=round(pr['base'], 3), now_2026=round(pr['now'], 3), rise=round(pr['d'], 3),
            feb_rise=round(pr['dFeb'], 3), trees_2025=round(pr['t25'], 3), trees_2026=round(pr['t26'], 3))})
    print(name, len(ps), flush=True)
json.dump({'type': 'FeatureCollection', 'features': feats}, open(f'{O}/patches.geojson', 'w'))
w = csv.DictWriter(open(f'{O}/counts.csv', 'w'), fieldnames=list(counts[0])); w.writeheader(); w.writerows(counts)
# ---- features (copied from s46 / s47)
CL = ['water', 'trees', 'grass', 'flooded_vegetation', 'crops', 'shrub_and_scrub', 'built', 'bare']
DW = ee.ImageCollection('GOOGLE/DYNAMICWORLD/V1'); CSP = ee.ImageCollection('GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED')
def mm(y, m): s = ee.Date.fromYMD(y, m, 1); return DW.filterDate(s, s.advance(1, 'month')).select(CL).mean()
b25 = ee.ImageCollection([mm(2025, m) for m in (1, 2, 3)]).median(); b26 = ee.ImageCollection([mm(2026, m) for m in (1, 2, 3)]).median()
def win(y): return ee.Filter.date(f'{y}-01-01', f'{y}-04-01')
def dwfreq(y):
    c = DW.filter(win(y)).select('label'); n = c.count()
    return ee.Image.cat([c.map(lambda i: i.eq(k)).sum().divide(n).rename(f'{nm}_freq_{y % 100}') for k, nm in ((6, 'built'), (1, 'trees'), (7, 'bare'), (4, 'crops'))])
def s2(y):
    c = (ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED').filter(win(y)).linkCollection(CSP, ['cs_cdf']).map(lambda i: i.updateMask(i.select('cs_cdf').gte(0.6)))).median()
    b = c.select(['B2', 'B3', 'B4', 'B8', 'B11']).divide(10000); t = y % 100
    bsi = b.expression('((s+r)-(n+bl))/((s+r)+(n+bl))', {'s': b.select('B11'), 'r': b.select('B4'), 'n': b.select('B8'), 'bl': b.select('B2')})
    return ee.Image.cat([b.normalizedDifference(['B8', 'B4']).rename(f'ndvi_{t}'), b.normalizedDifference(['B11', 'B8']).rename(f'ndbi_{t}'), bsi.rename(f'bsi_{t}'),
                         b.select(['B2', 'B3', 'B4']).reduce(ee.Reducer.mean()).rename(f'bright_{t}'), b.select('B11').rename(f'swir_{t}')])
def s1(y):
    c = (ee.ImageCollection('COPERNICUS/S1_GRD').filter(win(y)).filter(ee.Filter.eq('instrumentMode', 'IW'))
         .filter(ee.Filter.listContains('transmitterReceiverPolarisation', 'VH')).select(['VV', 'VH']))
    return c.mean().rename([f'vv_{y % 100}', f'vh_{y % 100}'])
ctx = DW.filter(win(2025)).select('built').mean().gte(0.5).focal_mean(1000, 'circle', 'meters').rename('ctx_built_2km')
img = ee.Image.cat([b25.rename([f'{c}_25' for c in CL]), b26.rename([f'{c}_26' for c in CL]),
                    mm(2025, 2).select(['built', 'crops', 'trees']).rename(['built_f25', 'crops_f25', 'trees_f25']),
                    mm(2026, 2).select(['built', 'crops', 'trees']).rename(['built_f26', 'crops_f26', 'trees_f26']),
                    dwfreq(2025), dwfreq(2026), s2(2025), s2(2026), s1(2025), s1(2026), ctx])
red = ee.Reducer.mean().combine(ee.Reducer.max().unweighted(), '', True)
fc = ee.FeatureCollection([ee.Feature(ee.Geometry(f['geometry']), {'id': f['properties']['id']}) for f in feats])
res = []
for i in range(0, len(feats), 60):
    res += img.reduceRegions(ee.FeatureCollection(fc.toList(60, i)), red, 10, crs='EPSG:32643', tileScale=4).getInfo()['features']
    print('features', i, flush=True)
rows = []
for f in res:
    p = f['properties']; r = {'id': p['id']}
    for k, v in p.items():
        if k == 'id': continue
        k2 = k.replace('_mean', '') if any(k.startswith(x) for x in ('built_freq', 'trees_freq', 'bare_freq', 'crops_freq', 'ndvi', 'ndbi', 'bsi', 'bright', 'swir', 'vv', 'vh', 'ctx')) else k
        if k2.endswith('_max') and k2 != 'built_26_max': continue
        r[k2] = round(v, 4) if isinstance(v, (int, float)) else v
    rows.append(r)
keys = ['id'] + sorted({k for r in rows for k in r} - {'id'})
w = csv.DictWriter(open(f'{O}/features.csv', 'w'), fieldnames=keys); w.writeheader(); w.writerows(rows)
print('patches', len(feats), 'features', len(rows))
