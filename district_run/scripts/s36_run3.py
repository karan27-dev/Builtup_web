"""Run 3 of the DW-only pilot (Deepti option 3 + fixes), 6 plain villages.
base  = median(Jan, Feb, Mar 2025) DW built;  now = median(Jan, Feb, Mar 2026)
drift = village median of the same change (removes whole-village shifts); done per month too
CONFIRMED : base < 0.30
            and (now - base - drift) >= 0.15
            and (Feb26 - Feb25 - driftFeb) >= 0.15                        [Deepti check]
            and >= 2 of Jan/Feb/Mar 2026 hold >= +0.15 vs same month 2025  [persistence, same month]
            and trees fall (now - base for trees, minus tree drift, < 0)
            and patch >= 4 px
PENDING   : base < 0.30, not confirmed, Nov26 - Nov25 - driftNov >= 0.15 (rise after March 2026; confirm Feb 2027)
Outputs dw_pilot/run3/*: counts, patches, check on v1 labels."""
import ee, csv, json, os, collections
from dr_common import *
init()
D = f'{ROOT}/district_run/ernakulam/dw_pilot'; O = f'{D}/run3'; os.makedirs(O, exist_ok=True)
VIL = {627965: 'Karukutty', 627964: 'Parakkadavu', 627981: 'Kunnukara', 627951: 'Kizhakkambalam', 627966: 'Mookkannoor', 627995: 'Edavanakkad'}
V = ee.FeatureCollection(f'{ASSETS}/villages_ernakulam')
DW = ee.ImageCollection('GOOGLE/DYNAMICWORLD/V1')
def mm(y, m, g, b='built'):
    s = ee.Date.fromYMD(y, m, 1); return DW.filterBounds(g).filterDate(s, s.advance(1, 'month')).select(b).mean()
def med(img, g):
    return ee.Number(img.reduceRegion(ee.Reducer.median(), g, 30, crs='EPSG:32643', maxPixels=1e9, tileScale=4).values().get(0))
def cen(g):
    pts = [c for poly in g['coordinates'] for c in poly[0]] if g['type'] == 'MultiPolygon' else g['coordinates'][0]
    return sum(x for x, _ in pts) / len(pts), sum(y for _, y in pts) / len(pts)
def run(code):
    g = V.filter(ee.Filter.Or(ee.Filter.eq('VILLAGE_CODE', code), ee.Filter.eq('VILLAGE_CODE', str(code)))).first().geometry()
    M = {(y, m): mm(y, m, g) for y in (2025, 2026) for m in (1, 2, 3, 11)}
    T = {(y, m): mm(y, m, g, 'trees') for y in (2025, 2026) for m in (1, 2, 3)}
    base = ee.ImageCollection([M[(2025, m)] for m in (1, 2, 3)]).median()
    now = ee.ImageCollection([M[(2026, m)] for m in (1, 2, 3)]).median()
    tb = ee.ImageCollection([T[(2025, m)] for m in (1, 2, 3)]).median(); tn = ee.ImageCollection([T[(2026, m)] for m in (1, 2, 3)]).median()
    dm = {m: M[(2026, m)].subtract(M[(2025, m)]) for m in (1, 2, 3, 11)}
    drift = ee.Dictionary({'all': med(now.subtract(base), g), 'tree': med(tn.subtract(tb), g), **{str(m): med(dm[m], g) for m in (1, 2, 3, 11)}}).getInfo()
    drift = {k: (v if v is not None else 0.0) for k, v in drift.items()}
    d = now.subtract(base).subtract(drift['all'])
    dc = {m: dm[m].subtract(drift[str(m)]) for m in (1, 2, 3, 11)}
    hold = ee.Image(0)
    for m in (1, 2, 3): hold = hold.add(dc[m].gte(0.15).unmask(0))
    treefall = tn.subtract(tb).subtract(drift['tree']).lt(0)
    low = base.lt(0.3)
    conf_px = low.And(d.gte(0.15)).And(dc[2].gte(0.15)).And(hold.gte(2)).And(treefall).unmask(0)
    size = conf_px.selfMask().connectedPixelCount(256, True).unmask(0)
    conf = conf_px.And(size.gte(4))
    pend = low.And(conf.Not()).And(dc[11].gte(0.15)).unmask(0).And(d.lt(0.15).unmask(1))
    # step-by-step funnel (pixel counts)
    steps = ee.Image.cat([low.rename('s1_base_lt_030'), low.And(d.gte(0.15)).rename('s2_rise_015'), low.And(d.gte(0.15)).And(dc[2].gte(0.15)).rename('s3_feb_check'),
                          low.And(d.gte(0.15)).And(dc[2].gte(0.15)).And(hold.gte(2)).rename('s4_persist'), conf_px.rename('s5_trees_fall'), conf.rename('s6_patch_ge4'),
                          conf.And(base.lt(0.2)).rename('conf_base_lt_020'), pend.rename('pending_nov')]).unmask(0)
    st = steps.reduceRegion(ee.Reducer.sum(), g, 10, crs='EPSG:32643', maxPixels=1e9, tileScale=4).getInfo()
    props = ee.Image.cat([base.rename('base'), now.rename('now'), d.rename('d'), dc[1].rename('dJan'), dc[2].rename('dFeb'), dc[3].rename('dMar'), dc[11].rename('dNov'),
                          tb.rename('t25'), tn.rename('t26')])
    pid = conf.selfMask().connectedComponents(ee.Kernel.square(1), 256).select('labels')
    polys = pid.addBands(conf.selfMask()).reduceToVectors(geometry=g, scale=10, crs='EPSG:32643', geometryType='polygon', eightConnected=True,
                                                          labelProperty='pid', reducer=ee.Reducer.count(), maxPixels=1e9, tileScale=4)
    pf = props.reduceRegions(polys, ee.Reducer.mean(), 10, crs='EPSG:32643', tileScale=4).getInfo()['features']
    return g, conf, pend, drift, st, pf
if __name__ == '__main__':
    lab = {r['pid']: r for r in csv.DictReader(open(f'{D}/labels_claude.csv'))}
    smp = {r['pid']: r for r in csv.DictReader(open(f'{D}/sample.csv'))}
    cnt, chk = [], []
    for code, name in VIL.items():
        g, conf, pend, drift, st, pf = run(code)
        cnt.append(dict(village=name, **{f'drift_{k}': round(v, 3) for k, v in drift.items()}, **{k: round(v) for k, v in st.items()}, patches=len(pf)))
        print(cnt[-1], flush=True)
        json.dump(pf, open(f'{O}/patches_{code}.json', 'w'))
        raw = json.load(open(f'{D}/raw_{code}.json')); feats = []
        for p, r in smp.items():
            if r['village'] != name: continue
            lon, lat = float(r['lon']), float(r['lat'])
            b = min(raw, key=lambda q: (cen(q['geometry'])[0] - lon) ** 2 + (cen(q['geometry'])[1] - lat) ** 2)
            feats.append(ee.Feature(ee.Geometry(b['geometry']), {'pid': p}))
        res = ee.Image.cat([conf.rename('conf'), pend.rename('pend')]).reduceRegions(ee.FeatureCollection(feats), ee.Reducer.mean(), 10, crs='EPSG:32643').getInfo()['features']
        for f in res:
            p = f['properties']; chk.append(dict(pid=p['pid'], village=name, label=lab[p['pid']]['label'], conf=round(p.get('conf') or 0, 2), pend=round(p.get('pend') or 0, 2)))
    for fn, rows in (('counts.csv', cnt), ('v1_labels_check.csv', chk)):
        w = csv.DictWriter(open(f'{O}/{fn}', 'w'), fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    J = [r for r in chk if r['label'] != 'UNC']
    for nm, sel in (('confirmed (>=25% px)', lambda r: r['conf'] >= 0.25), ('pending (>=25% px)', lambda r: r['pend'] >= 0.25), ('dropped', lambda r: r['conf'] < 0.25 and r['pend'] < 0.25)):
        R = [r for r in J if sel(r)]; print(f'{nm:22s} n={len(R):2d}', dict(collections.Counter(r['label'] for r in R)))
    print('NEW kept:', [r['pid'] for r in J if r['label'] == 'NEW' and r['conf'] >= 0.25], 'NEW lost:', [r['pid'] for r in J if r['label'] == 'NEW' and r['conf'] < 0.25])
