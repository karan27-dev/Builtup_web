"""DW-only pilot, rule v2 (Karan, 3 Dec 2026): base = Feb 2025.
Good months in order: Feb25 | Mar25 Nov25 Jan26 Feb26 Mar26 Nov26 (monthly mean DW built prob, masked if no clear look).
  low before : built Feb25 < 0.30
  jump month : first later month with built - Feb25 >= 0.15
  persistent : the next 2 clear months after the jump also stay >= Feb25 + 0.15 (else TEMPORARY, rejected)
  CONFIRMED  : low before + persistent jump at or before Feb26 + (Feb26 - Feb25 >= 0.15)
  RECENT     : low before + jump in Mar26 or Nov26 (persistent where a later month exists) -> pending next Feb
Outputs dw_pilot/v2_*.csv and checks the v1 labelled sample against v2."""
import ee, csv, json, os
from dr_common import *
init()
D = f'{ROOT}/district_run/ernakulam/dw_pilot'
VIL = {627965: 'Karukutty', 627964: 'Parakkadavu', 627981: 'Kunnukara', 627951: 'Kizhakkambalam', 627966: 'Mookkannoor', 627995: 'Edavanakkad'}
V = ee.FeatureCollection(f'{ASSETS}/villages_ernakulam')
DW = ee.ImageCollection('GOOGLE/DYNAMICWORLD/V1')
SEQ = [(2025, 3), (2025, 11), (2026, 1), (2026, 2), (2026, 3), (2026, 11)]; FEB26 = 3
def mb(y, m, g):
    s = ee.Date.fromYMD(y, m, 1); return DW.filterBounds(g).filterDate(s, s.advance(1, 'month')).select('built').mean()
def classify(g):
    base = mb(2025, 2, g)
    d = [mb(y, m, g).subtract(base) for y, m in SEQ]
    val = [x.mask().reduce(ee.Reducer.min()).unmask(0) for x in d]            # 1 = clear month
    up = [x.gte(0.15).unmask(0) for x in d]
    low = base.lt(0.3)
    seen = ee.Image(0); jumpk = ee.Image(-1); pers = ee.Image(0)
    for k in range(len(SEQ)):
        first = val[k].And(up[k]).And(seen.Not())
        # persistence: the next 2 clear months after k must be up
        ok = ee.Image(1); nvalid = ee.Image(0)
        for m in range(k + 1, len(SEQ)):
            consider = val[m].And(nvalid.lt(2))
            ok = ok.And(consider.Not().Or(up[m])); nvalid = nvalid.add(val[m])
        jumpk = jumpk.where(first, k); pers = pers.where(first, ok)
        seen = seen.Or(val[k].And(up[k]))
    feb_ok = up[FEB26].And(val[FEB26])
    cls = (ee.Image(0)
           .where(low.And(jumpk.gte(0)).And(pers.Not()), 3)                                      # temporary
           .where(low.And(jumpk.gte(0)).And(jumpk.lte(FEB26)).And(pers).And(feb_ok), 1)          # confirmed
           .where(low.And(jumpk.gt(FEB26)).And(pers), 2)                                         # recent pending
           .rename('cls').updateMask(base.mask()).clip(g))
    return cls, jumpk.rename('jump').clip(g), base
def cen(g):
    pts = [c for poly in g['coordinates'] for c in poly[0]] if g['type'] == 'MultiPolygon' else g['coordinates'][0]
    return sum(x for x, _ in pts) / len(pts), sum(y for _, y in pts) / len(pts)
cnt, chk = [], []
lab = {r['pid']: r for r in csv.DictReader(open(f'{D}/labels_claude.csv'))}
smp = {r['pid']: r for r in csv.DictReader(open(f'{D}/sample.csv'))}
for code, name in VIL.items():
    f = V.filter(ee.Filter.Or(ee.Filter.eq('VILLAGE_CODE', code), ee.Filter.eq('VILLAGE_CODE', str(code)))).first(); g = f.geometry()
    cls, jump, base = classify(g)
    st = ee.Image.cat([cls.eq(k).rename(f'c{k}') for k in (1, 2, 3)] + [cls.eq(1).And(jump.eq(k)).rename(f'conf_j{k}') for k in range(4)]) \
        .reduceRegion(ee.Reducer.sum(), g, 10, crs='EPSG:32643', maxPixels=1e9, tileScale=4).getInfo()
    cnt.append(dict(village=name, **{k: round(v or 0) for k, v in st.items()})); print(cnt[-1], flush=True)
    # labelled v1 patches: share of their pixels that v2 confirms / flags recent / calls temporary
    raw = json.load(open(f'{D}/raw_{code}.json'))
    pids = [p for p, r in smp.items() if r['village'] == name]
    feats = []
    for p in pids:
        lon, lat = float(smp[p]['lon']), float(smp[p]['lat'])
        best = min(raw, key=lambda q: (cen(q['geometry'])[0] - lon) ** 2 + (cen(q['geometry'])[1] - lat) ** 2)
        feats.append(ee.Feature(ee.Geometry(best['geometry']), {'pid': p}))
    oh = ee.Image.cat([cls.eq(1).rename('conf'), cls.eq(2).rename('recent'), cls.eq(3).rename('temp')])
    for ft in oh.reduceRegions(ee.FeatureCollection(feats), ee.Reducer.mean(), 10, crs='EPSG:32643').getInfo()['features']:
        p = ft['properties']; chk.append(dict(pid=p['pid'], village=name, label=lab[p['pid']]['label'], conf=round(p.get('conf') or 0, 2),
                                             recent=round(p.get('recent') or 0, 2), temp=round(p.get('temp') or 0, 2)))
for fn, rows in (('v2_pixels_by_village.csv', cnt), ('v2_vs_v1_labels.csv', chk)):
    w = csv.DictWriter(open(f'{D}/{fn}', 'w'), fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
J = [r for r in chk if r['label'] != 'UNC']
for name, sel in (('v2 confirmed (>=50% px)', lambda r: r['conf'] >= 0.5), ('v2 confirmed (any >=25% px)', lambda r: r['conf'] >= 0.25),
                  ('v2 recent', lambda r: r['recent'] >= 0.25), ('v2 temporary (rejected)', lambda r: r['temp'] >= 0.5), ('v2 drops it', lambda r: r['conf'] < 0.25 and r['recent'] < 0.25)):
    R = [r for r in J if sel(r)]; n = len(R)
    import collections; print(f'{name:30s} n={n:2d}', dict(collections.Counter(r['label'] for r in R)))
