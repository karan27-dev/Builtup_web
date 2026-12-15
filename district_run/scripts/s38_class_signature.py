"""Which DW classes separate real construction from tree cutting / no change?
For every labelled patch (run-1 sample P*, run-3 sample R*): base (median Jan-Mar 2025) and now (median Jan-Mar 2026)
of all DW class probabilities, and the change. Output: dw_pilot/class_signature.csv"""
import ee, csv, json
from dr_common import *
init()
D = f'{ROOT}/district_run/ernakulam/dw_pilot'
VIL = {627965: 'Karukutty', 627964: 'Parakkadavu', 627981: 'Kunnukara', 627951: 'Kizhakkambalam', 627966: 'Mookkannoor', 627995: 'Edavanakkad'}
CODE = {v: k for k, v in VIL.items()}
CL = ['water', 'trees', 'grass', 'flooded_vegetation', 'crops', 'shrub_and_scrub', 'built', 'bare']
DW = ee.ImageCollection('GOOGLE/DYNAMICWORLD/V1')
def cen(g):
    pts = [c for poly in g['coordinates'] for c in poly[0]] if g['type'] == 'MultiPolygon' else g['coordinates'][0]
    return sum(x for x, _ in pts) / len(pts), sum(y for _, y in pts) / len(pts)
def yr(y):
    ims = []
    for m in (1, 2, 3):
        s = ee.Date.fromYMD(y, m, 1); ims.append(DW.filterDate(s, s.advance(1, 'month')).select(CL).mean())
    return ee.ImageCollection(ims).median()
img = ee.Image.cat([yr(2025).rename([f'{c}_25' for c in CL]), yr(2026).rename([f'{c}_26' for c in CL])])
feats, meta = [], {}
for tag, lab_f, smp_f, raw_f in (('v1', f'{D}/labels_claude.csv', f'{D}/sample.csv', f'{D}/raw_{{}}.json'),
                                  ('r3', f'{D}/run3/labels_claude.csv', f'{D}/run3/sample.csv', f'{D}/run3/patches_{{}}.json')):
    lab = {r['pid']: r['label'] for r in csv.DictReader(open(lab_f))}
    raws = {}
    for r in csv.DictReader(open(smp_f)):
        if lab[r['pid']] == 'UNC': continue
        code = CODE[r['village']]
        raws.setdefault(code, json.load(open(raw_f.format(code))))
        lon, lat = float(r['lon']), float(r['lat'])
        b = min(raws[code], key=lambda q: (cen(q['geometry'])[0] - lon) ** 2 + (cen(q['geometry'])[1] - lat) ** 2)
        feats.append(ee.Feature(ee.Geometry(b['geometry']), {'pid': r['pid']})); meta[r['pid']] = dict(set=tag, label=lab[r['pid']], village=r['village'], px=r['px'])
res = img.reduceRegions(ee.FeatureCollection(feats), ee.Reducer.mean(), 10, crs='EPSG:32643', tileScale=4).getInfo()['features']
rows = []
for f in res:
    p = f['properties']; row = dict(pid=p['pid'], **meta[p['pid']])
    for c in CL:
        row[f'{c}_25'] = round(p.get(f'{c}_25') or 0, 3); row[f'{c}_26'] = round(p.get(f'{c}_26') or 0, 3); row[f'd_{c}'] = round(row[f'{c}_26'] - row[f'{c}_25'], 3)
    rows.append(row)
w = csv.DictWriter(open(f'{D}/class_signature.csv', 'w'), fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
import statistics as st
grp = {'construction (NEW/CLR/NEAR)': ('NEW', 'CLR', 'NEAR'), 'NEW only': ('NEW',), 'VEG': ('VEG',), 'NC': ('NC',)}
print(f"{'group':28s} n  " + ' '.join(f'{c[:6]:>7s}' for c in CL) + '   (median change 2025->2026)')
for g, ls in grp.items():
    R = [r for r in rows if r['label'] in ls]
    print(f'{g:28s} {len(R):2d} ' + ' '.join(f"{st.median(r[f'd_{c}'] for r in R):7.3f}" for c in CL))
print('levels 2026 median')
for g, ls in grp.items():
    R = [r for r in rows if r['label'] in ls]
    print(f'{g:28s} {len(R):2d} ' + ' '.join(f"{st.median(r[f'{c}_26'] for r in R):7.3f}" for c in CL))
