"""STEP 2c (TEST) - Branch C: bare / construction-site -> building. Needs dw_patches.geojson + infill_patches.geojson.
Why: a plot already cleared or under construction in Jan-Mar of YEAR_BEFORE is missed by both branches:
  - DW already calls a construction site 'built' (0.55-0.75), so Branch A (base < 0.30) cannot fire;
  - bare laterite is already bright and has no greenery, so Branch B's d_bright >= 0.04 and d_ndvi <= -0.05 fail;
  - finished flat roofs can LOWER VH vs site clutter, so Branch B's d_vh >= 0 fails.
Rule (pixel, thresholds relative to the village like Branch B):
  site_before : ndvi_before < 0.30 (cleared / bare / built), DW water < 0.5, Open Buildings Temporal 2023 presence < 0.30
  change      : (z_bright >= 2.0 and brightness same-month rise > village p90 in >= 2 of Jan/Feb/Mar)
             or (z_vv >= 2.0 and VV same-month rise > village p90 in >= 2 of Jan/Feb/Mar)      [radar double bounce]
  not already in a Branch A rule patch or a Branch B selected patch (no buffer); >= 3 connected px
Patch checks: bright_after >= 0.10, ndvi_after < 0.35, area >= 300 m2
Final keep  : d_bright >= 0.04 OR area >= 1000 m2 -> NEW_BARE, else BARE_LOW (tuned on Kizhakkambalam 108 judged; not yet validated elsewhere)
Output: bare_candidates.geojson, bare_patches.geojson (branch C_BARE, final_class NEW_BARE), bare_counts.csv"""
import ee, csv
from config import *
init()

CSP = ee.ImageCollection('GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED')
DW = ee.ImageCollection('GOOGLE/DYNAMICWORLD/V1')
C_NDVI0, C_Z, C_PCTL, C_MIN_PX = 0.30, 2.0, 90, 3
C_BRIGHT1, C_NDVI1, C_AREA = 0.10, 0.35, 300
C_KEEP_DBRIGHT, C_KEEP_AREA = 0.04, 1000   # final keep: d_bright >= 0.04 OR area >= 1000 m2 (Kizhakkambalam test: P 0.33 -> 0.68)
OB_MAX = 0.30


def s2(a, b):
    c = (ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED').filterDate(a, b).linkCollection(CSP, ['cs_cdf'])
         .map(lambda i: i.updateMask(i.select('cs_cdf').gte(0.6)))).median()
    x = c.select(['B2', 'B3', 'B4', 'B8']).divide(10000)
    return x.select(['B2', 'B3', 'B4']).reduce(ee.Reducer.mean()).rename('bright').addBands(x.normalizedDifference(['B8', 'B4']).rename('ndvi'))


def s1(a, b):
    return (ee.ImageCollection('COPERNICUS/S1_GRD').filterDate(a, b).filter(ee.Filter.eq('instrumentMode', 'IW'))
            .filter(ee.Filter.listContains('transmitterReceiverPolarisation', 'VH')).select(['VV', 'VH']).mean())


def stats(img, g, p=(16, 50, 84, C_PCTL)):
    return img.reduceRegion(ee.Reducer.percentile(list(p)), g, 10, crs=CRS, maxPixels=1e9, tileScale=4).getInfo()


def z(img, g):
    s = stats(img.rename('x'), g)
    return img.subtract(s['x_p50']).divide(max((s['x_p84'] - s['x_p16']) / 2, 1e-4))


def hold(get, g):
    h = ee.Image(0)
    for m in MONTHS:
        a = ee.Date.fromYMD(Y0, m, 1); b = ee.Date.fromYMD(Y1, m, 1)
        d = get(b, b.advance(1, 'month')).subtract(get(a, a.advance(1, 'month')))
        st = stats(d.rename('x'), g, (C_PCTL,))   # one percentile -> key is just 'x'
        h = h.add(d.gt(st.get(f'x_p{C_PCTL}', st.get('x'))).unmask(0))
    return h


if __name__ == '__main__':
    A0, A1 = s2(f'{Y0}-01-01', f'{Y0}-04-01'), s2(f'{Y1}-01-01', f'{Y1}-04-01')
    R0, R1 = s1(f'{Y0}-01-01', f'{Y0}-04-01'), s1(f'{Y1}-01-01', f'{Y1}-04-01')
    d_b = A1.select('bright').subtract(A0.select('bright')); d_n = A1.select('ndvi').subtract(A0.select('ndvi'))
    d_vv = R1.select('VV').subtract(R0.select('VV')); d_vh = R1.select('VH').subtract(R0.select('VH'))
    water = DW.filterDate(f'{Y0}-01-01', f'{Y0}-04-01').select('water').mean()
    OBT = ee.ImageCollection('GOOGLE/Research/open-buildings-temporal/v1').filterDate(f'{OB_YEAR}-01-01', f'{OB_YEAR + 1}-01-01')
    old = read_geojson(f'{OUT}/dw_patches.geojson') + read_geojson(f'{OUT}/infill_patches.geojson')
    cands, sel, counts = [], [], []
    for code, name in villages():
        g = geom(code)
        ob = OBT.filterBounds(g).mosaic().select('building_presence').unmask(0)
        mine = [f for f in old if f['properties']['village_code'] == code]
        free = ee.Image(1)
        if mine:
            free = ee.Image(0).paint(ee.FeatureCollection([ee.Feature(ee.Geometry(f['geometry'])) for f in mine]), 1).eq(0)
        zb, zv = z(d_b, g), z(d_vv, g)
        hb = hold(lambda a, b: s2(a, b).select('bright'), g)
        hv = hold(lambda a, b: s1(a, b).select('VV'), g)
        site0 = A0.select('ndvi').lt(C_NDVI0).And(water.lt(0.5)).And(ob.reproject(CRS, None, 10).lt(OB_MAX))
        chg = zb.gte(C_Z).And(hb.gte(2)).Or(zv.gte(C_Z).And(hv.gte(2)))
        cand = site0.And(chg).And(free).unmask(0).clip(g)
        cand = cand.And(cand.selfMask().connectedPixelCount(64, True).unmask(0).gte(C_MIN_PX))
        pid = cand.selfMask().connectedComponents(ee.Kernel.square(1), 64).select('labels')
        polys = pid.addBands(cand.selfMask()).reduceToVectors(geometry=g, scale=10, crs=CRS, geometryType='polygon', eightConnected=True,
                                                              labelProperty='pid', reducer=ee.Reducer.count(), maxPixels=1e9, tileScale=4)
        props = ee.Image.cat([d_b.rename('d_bright'), zb.rename('z_bright'), zv.rename('z_vv'), d_vv.rename('d_vv'), d_vh.rename('d_vh'),
                              d_n.rename('d_ndvi'), A0.select('ndvi').rename('ndvi_before'), A1.select('ndvi').rename('ndvi_after'),
                              A0.select('bright').rename('bright_before'), A1.select('bright').rename('bright_after'), ob.rename('t_presence')])
        pf = fetch_all(props.reduceRegions(polys, ee.Reducer.mean(), 10, crs=CRS, tileScale=4))
        pf = sorted(pf, key=lambda f: -f['properties']['count'])
        ns = 0
        for i, f in enumerate(pf, 1):
            q = f['properties']
            pr = dict(id=f'BARE-{code}-{i:03d}', branch='C_BARE', village_code=code, village=name, area_m2=q['count'] * 100,
                      **{k: round(q.get(k) or 0, 3) for k in ('z_bright', 'z_vv', 'd_bright', 'd_vv', 'd_vh', 'd_ndvi', 'ndvi_before',
                                                             'ndvi_after', 'bright_before', 'bright_after', 't_presence')})
            pr['trigger'] = '+'.join(t for t, ok in (('bright', pr['z_bright'] >= C_Z), ('radar', pr['z_vv'] >= C_Z)) if ok) or 'mixed'
            ok = pr['bright_after'] >= C_BRIGHT1 and pr['ndvi_after'] < C_NDVI1 and pr['area_m2'] >= C_AREA
            pr['final_class'] = ('NEW_BARE' if (pr['d_bright'] >= C_KEEP_DBRIGHT or pr['area_m2'] >= C_KEEP_AREA) else 'BARE_LOW') if ok else 'BARE_REJECTED'
            ft = {'type': 'Feature', 'geometry': f['geometry'], 'properties': pr}
            cands.append(ft)
            if ok:
                sel.append(ft); ns += pr['final_class'] == 'NEW_BARE'
        counts.append(dict(village_code=code, village=name, candidates=len(pf), selected=ns))
        print(counts[-1], flush=True)
    write_geojson(f'{OUT}/bare_candidates.geojson', cands)
    write_geojson(f'{OUT}/bare_patches.geojson', sel)
    w = csv.DictWriter(open(f'{OUT}/bare_counts.csv', 'w'), fieldnames=list(counts[0])); w.writeheader(); w.writerows(counts)
    print('Branch C candidates', len(cands), 'selected', len(sel))
