"""Build web/patches.json + cards_map.json for the combined-pipeline plain portal.
Branch A: combined_plain/branchA_scored.csv (+ notes, cards from dw_pilot folders).
Branch B: pilot 6 villages (dw_pilot/infill, fully judged) + other plain units (combined_plain/infill_*; sampled, weights N/n per stratum)."""
import json, csv, glob, os, sys, math
import pandas as pd, numpy as np
sys.path.insert(0, '/Users/karan/Desktop/Kerala/combined_pipeline/pipeline')
from l1_model import prep, score
P = '/Users/karan/Desktop/Kerala/district_run/ernakulam/dw_pilot'; O = '/Users/karan/Desktop/Kerala/district_run/ernakulam/combined_plain'; W = f'{O}/web'
def cen(g):
    pts = [c for poly in g['coordinates'] for c in poly[0]] if g['type'] == 'MultiPolygon' else g['coordinates'][0]
    return sum(x for x, _ in pts) / len(pts), sum(y for _, y in pts) / len(pts)
cards = {}
for d in [f'{P}/final/cards', f'{P}/batch2/cards'] + glob.glob(f'{P}/groups/*/cards') + glob.glob(f'{P}/plain_groups/*/cards') + glob.glob(f'{P}/remaining/*/cards') \
        + glob.glob(f'{P}/infill/*/cards') + glob.glob(f'{O}/infill_check/c*/cards') + [f'{O}/A_cards_extra/cards']:
    for f in glob.glob(f'{d}/*.jpg'): cards.setdefault(os.path.basename(f)[:-4], f)
notes = {}
for f in [f'{P}/batch2/claude_labels.csv'] + glob.glob(f'{P}/*/*/claude_labels.csv') + [f'{P}/infill/claude_labels_all.csv', f'{O}/infill_check/claude_labels.csv']:
    if os.path.exists(f):
        for r in csv.DictReader(open(f)): notes[r['id']] = r.get('note', '')
U = {int(r['VILLAGE_CODE']): (r['name'] if not r['name'].startswith('town') else f"{r['taluk']} town {r['VILLAGE_CODE']}") for r in csv.DictReader(open(f'{O}/plain_units.csv'))}
PC = {'Karukutty': 627965, 'Parakkadavu': 627964, 'Kunnukara': 627981, 'Kizhakkambalam': 627951, 'Mookkannoor': 627966, 'Edavanakkad': 627995}
geo = {f['properties']['id']: f['geometry'] for f in json.load(open(f'{O}/dw_patches.geojson'))['features']}
A = pd.read_csv(f'{O}/branchA_scored_v2.csv'); A['label'] = A['label_v2']; A.loc[A.set == 'Group G1', 'w'] = 1.0
out = []
for r in A.itertuples():
    lon, lat = cen(geo[r.id]); j = bool(r.judged) and isinstance(r.label, str)
    out.append(dict(id=r.id, br='A', v=U[int(r.village_code)], area=int(r.area_m2), lon=lon, lat=lat, s=None if pd.isna(r.score) else round(r.score, 3),
                    w=round(r.w, 3) if j else None, c=r.label if j else '', cn=notes.get(r.id, ''), card=r.id in cards))
# Branch B pilot (all judged)
gp = {f['properties']['id']: f for f in json.load(open(f'{P}/infill/infill_selected.geojson'))['features']}
ob = pd.read_csv(f'{P}/infill/openbuildings_overlap.csv').set_index('id'); sc = pd.read_csv(f'{P}/infill/scores_L1.csv').set_index('id')
lab = pd.read_csv(f'{P}/infill/claude_labels_all.csv').set_index('id')
for i, f in gp.items():
    lon, lat = cen(f['geometry']); t = float(ob.t23.get(i, 0))
    out.append(dict(id=i, br='B', v=U[PC[f['properties']['village']]], area=int(f['properties']['area_m2']), lon=lon, lat=lat, s=None if pd.isna(sc.score.get(i)) else round(float(sc.score[i]), 3),
                    w=1.0, c=lab.claude_label.get(i, ''), cn=notes.get(i, ''), card=i in cards, ex=int(t >= 0.3), t=round(t, 2)))
# Branch B other plain units
if os.path.exists(f'{O}/infill_patches.geojson'):
    F = json.load(open(f'{O}/infill_patches.geojson'))['features']
    obn = pd.read_csv(f'{O}/infill_openbuildings.csv').set_index('id') if os.path.exists(f'{O}/infill_openbuildings.csv') else None
    scn = {}
    if os.path.exists(f'{O}/infill_features.csv'):
        x = pd.read_csv(f'{O}/infill_features.csv'); x['area_m2'] = x.id.map({f['properties']['id']: f['properties']['area_m2'] for f in F}); x = prep(x); scn = dict(zip(x.id, score(x)))
    labn = pd.read_csv(f'{O}/infill_check/claude_labels.csv').set_index('id') if os.path.exists(f'{O}/infill_check/claude_labels.csv') else pd.DataFrame(columns=['claude_label'])
    smp = json.load(open(f'{O}/infill_check/sample.json')) if os.path.exists(f'{O}/infill_check/sample.json') else {'weights': {}}
    for f in F:
        p = f['properties']; i = p['id']; lon, lat = cen(f['geometry'])
        t = float(obn.t_presence.get(i, 0)) if obn is not None else 0.0; s = scn.get(i)
        c = labn.claude_label.get(i, '') if i in labn.index else ''
        out.append(dict(id=i, br='B', v=U[int(p['village_code'])], area=int(p['area_m2']), lon=lon, lat=lat, s=None if s is None or (isinstance(s, float) and math.isnan(s)) else round(float(s), 3),
                        w=smp['weights'].get(i), c=c, cn=notes.get(i, ''), card=i in cards, ex=int(t >= 0.3), t=round(t, 2)))
json.dump(out, open(f'{W}/patches.json', 'w'))
json.dump({k: v for k, v in cards.items() if any(o['id'] == k for o in out)} if len(out) < 0 else cards, open(f'{W}/cards_map.json', 'w'))
print('patches', len(out), 'A', sum(o['br'] == 'A' for o in out), 'B', sum(o['br'] == 'B' for o in out), 'with card', sum(o['card'] for o in out))
# patch outlines for the live Wayback viewer
G = {f['properties']['id']: f['geometry'] for f in json.load(open(f'{O}/dw_patches.geojson'))['features']}
G.update({f['properties']['id']: f['geometry'] for f in json.load(open(f'{P}/infill/infill_selected.geojson'))['features']})
if os.path.exists(f'{O}/infill_patches.geojson'):
    G.update({f['properties']['id']: f['geometry'] for f in json.load(open(f'{O}/infill_patches.geojson'))['features']})
json.dump(G, open(f'{W}/geoms.json', 'w'), separators=(',', ':'))
print('geoms', len(G))
