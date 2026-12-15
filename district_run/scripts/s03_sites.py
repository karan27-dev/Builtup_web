"""Steps 6 (σ floor), 9 (z-score), 10 (vote), 11 (sites ≥ 400 m²). Exports site polygons with per-site statistics."""
import sys, json, ee
from dr_common import *
from dr_lib import SIG, SIGN
init()
DIST = sys.argv[1] if len(sys.argv) > 1 else 'Ernakulam'
dl = DIST.lower()
V = ee.FeatureCollection(f'{ASSETS}/villages_{dl}')
B = ee.Image(f'{ASSETS}/{dl}_base')
geom = V.geometry()

valid = (B.select('water').Or(B.select('coconut')).Or(B.select('steep')).Or(B.select('quarry'))
         .Or(B.select('built_exist'))).Not()

# Step 6: σ floor = p25 of σ per terrain class (computed on unmasked land pixels)
import os
FP = f'{ROOT}/district_run/{dl}/sigma_floors.json'
floors = {int(k): v for k, v in json.load(open(FP)).items()} if os.path.exists(FP) else {}
for c in ([] if floors else (0, 1, 2)):
    r = B.select([f'sd_{s}' for s in SIG]).updateMask(B.select('tclass').eq(c).And(valid)) \
         .reduceRegion(ee.Reducer.percentile([25]), geom, 30, maxPixels=1e10, bestEffort=True, tileScale=4).getInfo()
    floors[c] = {s: r.get(f'sd_{s}') for s in SIG}
print('σ floors', json.dumps(floors, indent=1))
json.dump(floors, open(FP, 'w'), indent=1)

def floor_img(s):
    return ee.Image(0).where(B.select('tclass').eq(0), floors[0][s] or 0) \
                      .where(B.select('tclass').eq(1), floors[1][s] or floors[0][s] or 0) \
                      .where(B.select('tclass').eq(2), floors[2][s] or floors[1][s] or 0)

# Step 9: z = Δ / max(σ, floor); NDVI flipped; radar signals only where no layover/shadow
thr = ee.Image(3).where(B.select('unstable').eq(1), 4)
zs, ps = [], []
for s in SIG:
    z = B.select(f'd_{s}').multiply(SIGN[s]).divide(B.select(f'sd_{s}').max(floor_img(s))).rename(f'z_{s}')
    if s in ('vv', 'ratio'):
        z = z.updateMask(B.select('radar_ok'))
    zs.append(z)
    # M6: also require a minimum real-world change, so a near-zero σ cannot turn a tiny shift into a 'signal'
    dmin = {'p': 0.10, 'vv': 1.5, 'ratio': 1.5, 'ndvi': 0.10, 'bsi': 0.05, 'ndbi': 0.05}[s]
    big_enough = B.select(f'd_{s}').multiply(SIGN[s]).gte(dmin)
    ps.append(z.gt(thr).And(big_enough).unmask(0).rename(f'pass_{s}'))
Z = ee.Image.cat(zs); P = ee.Image.cat(ps)
votes = P.reduce(ee.Reducer.sum()).rename('votes')

# Steps 10–11: ≥ 2 votes on unmasked land, sites of ≥ 4 connected pixels (8-connected)
keep = votes.gte(2).And(valid).selfMask()
keep = keep.updateMask(keep.connectedPixelCount(100, True).gte(4))
sites = keep.reduceToVectors(geometry=geom, scale=10, crs='EPSG:32643', geometryType='polygon',
                             eightConnected=True, labelProperty='k', maxPixels=1e11)
stats = ee.Image.cat(Z, P, votes, B.select(['p25', 'p26', 'ndvi25', 'ndvi26', 'unstable', 'radar_ok', 'tclass',
                                            'd_vv', 'd_p', 'd_ndvi', 'sd_vv']))
sites = stats.reduceRegions(collection=sites, reducer=ee.Reducer.mean(), scale=10, crs='EPSG:32643', tileScale=8)
sites = sites.map(lambda f: f.set('area_m2', f.geometry().area(1)))
t = ee.batch.Export.table.toAsset(sites, f'{dl}_sites_v2', f'{ASSETS}/{dl}_sites_v2'); t.start(); print('sites export', t.id)

# per-pixel products for Drive (z-scores, votes, valid mask)
ee.batch.Export.image.toDrive(image=ee.Image.cat(Z.unmask(-99), votes, valid.rename('valid')).toFloat(),
                              description=f'{dl}_zscores_votes_v2', folder='Kerala_Builtup_' + DIST, region=geom.bounds(),
                              scale=10, crs='EPSG:32643', maxPixels=1e11).start()
