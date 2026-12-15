"""DW-only pilot (team rule, Dec 2026) on 6 plain villages of Ernakulam.
Months: Jan, Feb, Mar, Nov (the cloud-free months), year 2025 vs year 2026.
Per pixel: monthly mean DW built / crops / trees probability, then the median of the 4 months = base for that year.
  EXISTING   built25 >= 0.30 and crops25 < 0.20
  NEW_STRONG built25 <  0.30 and built26 >= 0.30            and crops26 < crops25
  NEW_WEAK   0.15 <= built26 < 0.30 and built26 - built25 >= 0.15 and crops26 < crops25
  feb_ok     Feb 2026 built >= Feb 2025 built + 0.15  (Deepti's check; kept as a flag so its effect can be seen)
Output: dw_pilot/pixels_by_village.csv, dw_pilot/patches.csv (connected new-built patches), dw_pilot/monthly_village.csv"""
import ee, csv, json, os
from dr_common import *
init()
OUT = f'{ROOT}/district_run/ernakulam/dw_pilot'; os.makedirs(OUT, exist_ok=True)
VIL = {627965: 'Karukutty', 627964: 'Parakkadavu', 627981: 'Kunnukara', 627951: 'Kizhakkambalam', 627966: 'Mookkannoor', 627995: 'Edavanakkad'}
V = ee.FeatureCollection(f'{ASSETS}/villages_ernakulam').filter(ee.Filter.inList('VILLAGE_CODE', list(VIL) + [str(k) for k in VIL]))
DW = ee.ImageCollection('GOOGLE/DYNAMICWORLD/V1')
MONTHS = [1, 2, 3, 11]; B = ['built', 'crops', 'trees']
def month_img(y, m, geom):
    s = ee.Date.fromYMD(y, m, 1); c = DW.filterBounds(geom).filterDate(s, s.advance(1, 'month'))
    n = c.select('label').count().rename('n')
    return c.select(B).mean().addBands(n).updateMask(n.gt(0))
def year_base(y, geom):
    return ee.ImageCollection([month_img(y, m, geom).select(B) for m in MONTHS]).median()
def run(code):
    f = V.filter(ee.Filter.Or(ee.Filter.eq('VILLAGE_CODE', code), ee.Filter.eq('VILLAGE_CODE', str(code)))).first(); g = f.geometry()
    a, b = year_base(2025, g), year_base(2026, g)
    b25, c25, b26, c26 = a.select('built'), a.select('crops'), b.select('built'), b.select('crops')
    feb = month_img(2026, 2, g).select('built').subtract(month_img(2025, 2, g).select('built'))
    existing = b25.gte(0.3).And(c25.lt(0.2))
    strong = b25.lt(0.3).And(b26.gte(0.3)).And(c26.lt(c25))
    weak = b26.gte(0.15).And(b26.lt(0.3)).And(b26.subtract(b25).gte(0.15)).And(c26.lt(c25))
    cls = ee.Image(0).where(existing, 1).where(strong, 2).where(weak, 3).rename('cls').updateMask(b25.mask().And(b26.mask())).clip(g)
    febok = feb.gte(0.15).rename('feb_ok')
    # pixel counts per class (+ feb flag, + existing with crops low check)
    st = ee.Image.cat([cls.eq(k).rename(f'c{k}') for k in range(4)] + [cls.eq(2).And(febok).rename('c2feb'), cls.eq(3).And(febok).rename('c3feb'),
                       b25.gte(0.3).rename('b25ge30')]).reduceRegion(ee.Reducer.sum(), g, 10, crs='EPSG:32643', maxPixels=1e9, tileScale=4).getInfo()
    # patches of new built (strong or weak), 8-connected
    new = cls.gte(2).selfMask()
    pid = new.connectedComponents(ee.Kernel.square(1), 256).select('labels')
    props = ee.Image.cat([b25.rename('b25'), b26.rename('b26'), c25.rename('c25'), c26.rename('c26'), a.select('trees').rename('t25'), b.select('trees').rename('t26'),
                          feb.rename('dfeb'), cls.eq(2).rename('strong'), febok.unmask(0).rename('feb_ok')])
    polys = pid.addBands(new).reduceToVectors(geometry=g, scale=10, crs='EPSG:32643', geometryType='polygon', eightConnected=True,
                                             labelProperty='pid', reducer=ee.Reducer.count(), maxPixels=1e9, tileScale=4)
    res = props.reduceRegions(polys, ee.Reducer.mean(), 10, crs='EPSG:32643', tileScale=4)
    pf = res.getInfo()['features']
    return st, pf
pix, pat, mon = [], [], []
for code, name in VIL.items():
    st, pf = run(code)
    pix.append(dict(village_code=code, village=name, **{k: round(v or 0) for k, v in st.items()}))
    print(name, pix[-1], 'patches', len(pf), flush=True)
    json.dump(pf, open(f'{OUT}/raw_{code}.json', 'w'))
w = csv.DictWriter(open(f'{OUT}/pixels_by_village.csv', 'w'), fieldnames=list(pix[0])); w.writeheader(); w.writerows(pix)
