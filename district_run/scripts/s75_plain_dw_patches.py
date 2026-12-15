"""Collect every Branch-A (DW rule) patch of the Ernakulam PLAIN units into one geojson with village_code, for the combined pipeline run.
Output: ernakulam/combined_plain/dw_patches.geojson, plain_units.csv"""
import json, os, re, csv, glob
ROOT = '/Users/karan/Desktop/Kerala'; P = f'{ROOT}/district_run/ernakulam/dw_pilot'; O = f'{ROOT}/district_run/ernakulam/combined_plain'
TER = {r['VILLAGE_CODE']: r for r in csv.DictReader(open(f'{ROOT}/district_run/ernakulam/village_terrain.csv'))}
N2C = {r['VILLAGE_NAME'].split(' (')[0]: c for c, r in TER.items() if r['VILLAGE_NAME']}
N2C.update({'Thrikkariyoor': '628038', 'Thrikkakara North': '628002'})
for g, vs in json.load(open(f'{P}/remaining_groups.json')).items():
    for v in vs: N2C[v['name']] = str(v['code'])
def code_of(name):
    m = re.search(r'(\d{6})$', name); return m.group(1) if m else N2C.get(name.split(' (')[0])
files = [f'{P}/final/patches_all.geojson', f'{P}/batch2/patches.geojson'] + sorted(glob.glob(f'{P}/groups/G*/patches.geojson')) + \
        sorted(glob.glob(f'{P}/plain_groups/P*/patches.geojson')) + sorted(glob.glob(f'{P}/remaining/*/patches.geojson'))
out, seen, miss = [], set(), set()
for fn in files:
    for f in json.load(open(fn))['features']:
        p = f['properties']; c = code_of(p['village'])
        if c is None: miss.add(p['village']); continue
        if TER[c]['terrain'] != 'plain' or p['id'] in seen: continue
        seen.add(p['id'])
        out.append({'type': 'Feature', 'geometry': f['geometry'], 'properties': dict(id=p['id'], branch='A_DW', village_code=int(c), village=p['village'],
                    area_m2=p.get('area_m2'), src=fn.split('dw_pilot/')[1])})
json.dump({'type': 'FeatureCollection', 'features': out}, open(f'{O}/dw_patches.geojson', 'w'))
plain = [c for c, r in TER.items() if r['terrain'] == 'plain']
withp = {str(f['properties']['village_code']) for f in out}
w = csv.writer(open(f'{O}/plain_units.csv', 'w')); w.writerow(['VILLAGE_CODE', 'name', 'taluk', 'slope', 'dw_patches'])
for c in plain:
    w.writerow([c, TER[c]['VILLAGE_NAME'] or f'town {c}', TER[c]['TALUK'], round(float(TER[c]['slope']), 2), sum(1 for f in out if str(f['properties']['village_code']) == c)])
print('plain units', len(plain), 'with DW patches', len(withp), 'patches', len(out), 'unmapped names', miss)
