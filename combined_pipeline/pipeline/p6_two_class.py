"""p6: merge Branch A + B + C into TWO classes only, NEW_BUILTUP and CLR (clear / under-construction site).

Kept patches (max-recall union of all branches):
  Branch A  NEW_OPEN or DROPPED with L1 score >= CUTOFF2 (default 0.48)
  Branch B  NEW_INFILL                (REPAINT = existing building, not new: excluded)
  Branch C  NEW_BARE
Per patch, the 2026 (Jan-Mar) surface state decides the class:
  S2 bare-soil index (BSI), NDVI, Dynamic World P(bare) / P(built), S1 VV change.
  CLR          = 2026 surface still bare soil / site: BSI >= -0.02 and DW P(built) < 0.60
  NEW_BUILTUP  = everything else (a roof is there in 2026)
Output: OUT_DIR/two_class_patches.geojson
"""
import ee, json, os
from config import *

init()
CUTOFF2 = float(os.environ.get('CUTOFF2', 0.48))
CSP = ee.ImageCollection('GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED')
DW = ee.ImageCollection('GOOGLE/DYNAMICWORLD/V1')

# split rule, calibrated on 70 visually labelled NEW / CLR patches (Thrissur plain sample): 59/70 correct
#   CLR 13/19, NEW_BUILTUP 46/51.  DW P(bare) does not separate them in Kerala (median 0.04 both).
SPLIT_BSI = float(os.environ.get('SPLIT_BSI', -0.02))       # 2026 bare-soil index: soil / laterite site
SPLIT_DWBUILT = float(os.environ.get('SPLIT_DWBUILT', 0.60))  # DW 2026 P(built) still below roof level


def rule(p):
    """CLR when the 2026 surface is still bare soil (high BSI) and not yet a full roof (DW built < 0.60)."""
    bsi, dwu = p.get('bsi26'), p.get('dw_built26')
    if bsi is None or dwu is None:
        return 'NEW_BUILTUP'
    return 'CLR' if (bsi >= SPLIT_BSI and dwu < SPLIT_DWBUILT) else 'NEW_BUILTUP'


def s2(a, b):
    c = (ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED').filterDate(a, b).linkCollection(CSP, ['cs_cdf'])
         .map(lambda i: i.updateMask(i.select('cs_cdf').gte(0.6)))).median()
    x = c.select(['B2', 'B4', 'B8', 'B11']).divide(10000)
    bsi = x.expression('((S+R)-(N+B))/((S+R)+(N+B))', {'S': x.select('B11'), 'R': x.select('B4'), 'N': x.select('B8'), 'B': x.select('B2')})
    return bsi.rename('bsi26').addBands(x.normalizedDifference(['B8', 'B4']).rename('ndvi26'))


def s1vv(a, b):
    return (ee.ImageCollection('COPERNICUS/S1_GRD').filterDate(a, b).filter(ee.Filter.eq('instrumentMode', 'IW'))
            .filter(ee.Filter.listContains('transmitterReceiverPolarisation', 'VV')).select('VV').mean())


def kept(out):
    K = []
    for fn in ('combined_patches.geojson', 'bare_patches.geojson'):
        path = os.path.join(out, fn)
        if not os.path.exists(path):
            continue
        for f in read_geojson(path):
            p = f['properties']; c = p.get('final_class')
            if c in ('NEW_OPEN', 'DROPPED'):
                ok = p.get('score') is not None and p['score'] >= CUTOFF2
            else:
                ok = c in ('NEW_INFILL', 'NEW_BARE')
            if ok:
                p['src_class'] = c
                K.append(f)
    return K


def main():
    feats = kept(OUT)
    print('kept patches', len(feats), flush=True)
    if feats:
        y0, y1 = f'{Y1}-01-01', f'{Y1}-04-01'
        dw = DW.filterDate(y0, y1).select(['bare', 'built']).mean().rename(['dw_bare26', 'dw_built26'])
        vv = s1vv(y0, y1).subtract(s1vv(f'{Y0}-01-01', f'{Y0}-04-01')).rename('d_vv26')
        img = s2(y0, y1).addBands(dw).addBands(vv)
        out = {}
        for i in range(0, len(feats), 400):
            chunk = feats[i:i + 400]
            fc = ee.FeatureCollection([ee.Feature(ee.Geometry(f['geometry']), {'k': j}) for j, f in enumerate(chunk, i)])
            for r in img.reduceRegions(fc, ee.Reducer.mean(), 10, crs=CRS, tileScale=4).getInfo()['features']:
                out[r['properties']['k']] = r['properties']
        for j, f in enumerate(feats):
            r = out.get(j, {})
            for b in ('bsi26', 'ndvi26', 'dw_bare26', 'dw_built26', 'd_vv26'):
                v = r.get(b)
                f['properties'][b] = round(v, 4) if isinstance(v, (int, float)) else None
            f['properties']['class2'] = rule(f['properties'])
    write_geojson(os.path.join(OUT, 'two_class_patches.geojson'), feats)
    import collections
    print('two_class_patches', dict(collections.Counter(f['properties']['class2'] for f in feats)), flush=True)


if __name__ == '__main__':
    main()
