"""Stratified check sample of Branch-B (infill) patches for the 53 non-pilot plain units.
Strata: existing-in-2023 flag (ex=0 new list, ex=1 repaint list). n = 220 / 60 (or all). Weight = N_stratum / n_stratum.
Writes infill_check/sample.json (ids + weights), 4 chunk geojsons for card building."""
import json, random, os, pandas as pd
O = '/Users/karan/Desktop/Kerala/district_run/ernakulam/combined_plain'; C = f'{O}/infill_check'; os.makedirs(C, exist_ok=True)
F = json.load(open(f'{O}/infill_patches.geojson'))['features']
ob = pd.read_csv(f'{O}/infill_openbuildings.csv').set_index('id')
ex = {f['properties']['id']: int(ob.existing.get(f['properties']['id'], 0)) for f in F}
random.seed(23); ids, W = [], {}
for s, n in ((0, 220), (1, 60)):
    pool = [i for i in ex if ex[i] == s]; pick = random.sample(pool, min(n, len(pool)))
    for i in pick: W[i] = len(pool) / len(pick)
    ids += pick; print('stratum ex=%d N=%d n=%d' % (s, len(pool), len(pick)))
random.shuffle(ids)
json.dump({'ids': ids, 'weights': W}, open(f'{C}/sample.json', 'w'))
sel = [f for f in F if f['properties']['id'] in W]
for k in range(4):
    json.dump({'type': 'FeatureCollection', 'features': sel[k::4]}, open(f'{C}/chunk{k}.geojson', 'w'))
print('sample', len(ids))
