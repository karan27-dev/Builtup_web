"""Earth Engine building blocks for the final team methodology (Kerala New Built-up Detection, 2 Dec 2026)."""
import ee, json
from dr_common import ROOT, init
init()

SIG = ['p', 'vv', 'ratio', 'ndvi', 'bsi', 'ndbi']          # six change signals (Step 5)
SIGN = {'p': 1, 'vv': 1, 'ratio': 1, 'ndvi': -1, 'bsi': 1, 'ndbi': 1}   # NDVI flipped (Step 9)
CSP = ee.ImageCollection('GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED')
DEM = ee.ImageCollection('COPERNICUS/DEM/GLO30_2024_1').select('DEM').mosaic().setDefaultProjection('EPSG:4326', None, 30)
SLOPE = ee.Terrain.slope(DEM)
ASPECT = ee.Terrain.aspect(DEM)


def season_months():
    try:
        return json.load(open(f'{ROOT}/district_run/common_good_months.json'))['season_months']
    except Exception:
        return [12, 1, 2, 3]


def season_filter(y, months):
    """Season y = Dec(y-1)..Mar(y), restricted to the common good months (Steps 3–4)."""
    fs = []
    for m in months:
        yy = y - 1 if m == 12 else y
        s = ee.Date.fromYMD(yy, m, 1)
        fs.append(ee.Filter.date(s, s.advance(1, 'month')))
    return ee.Filter.Or(*fs) if len(fs) > 1 else fs[0]


def s2_col(region, flt):
    return (ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED').filterBounds(region).filter(flt)
            .linkCollection(CSP, ['cs_cdf'])
            .map(lambda i: i.updateMask(i.select('cs_cdf').gte(0.6))))


def s2_indices(img):
    ndvi = img.normalizedDifference(['B8', 'B4']).rename('ndvi')
    ndbi = img.normalizedDifference(['B11', 'B8']).rename('ndbi')
    bsi = img.expression('((S+R)-(N+B))/((S+R)+(N+B))',
                         {'S': img.select('B11'), 'R': img.select('B4'), 'N': img.select('B8'), 'B': img.select('B2')}).rename('bsi')
    return ee.Image.cat(ndvi, bsi, ndbi)


def radar_valid():
    """Layover/shadow mask for descending Sentinel-1 (Step 5, hilly villages). Look direction ≈ 280° (west);
    slopes facing the sensor point ≈ 100°. Layover: range slope toward sensor > incidence; shadow: away-slope > 90°−incidence."""
    inc = 39.0
    rad = ee.Image.constant(3.14159265 / 180)
    a = SLOPE.multiply(rad).tan().multiply(ASPECT.subtract(100).multiply(rad).cos()).atan().divide(rad)
    return a.lt(inc).And(a.multiply(-1).lt(90 - inc)).rename('radar_ok')


def s1_col(region, flt):
    return (ee.ImageCollection('COPERNICUS/S1_GRD').filterBounds(region).filter(flt)
            .filter(ee.Filter.eq('instrumentMode', 'IW'))
            .filter(ee.Filter.eq('orbitProperties_pass', 'DESCENDING'))
            .filter(ee.Filter.listContains('transmitterReceiverPolarisation', 'VH')))


def dw_col(region, flt):
    return ee.ImageCollection('GOOGLE/DYNAMICWORLD/V1').filterBounds(region).filter(flt)


def season_stack(region, y, months):
    f = season_filter(y, months)
    s2 = s2_indices(s2_col(region, f).median())
    s1 = s1_col(region, f).select(['VV', 'VH']).median()
    dw = dw_col(region, f).select(['built', 'trees', 'water']).mean()
    return ee.Image.cat(
        dw.select('built').rename('p'),
        s1.select('VV').rename('vv'),
        s1.select('VV').subtract(s1.select('VH')).rename('ratio'),
        s2,
        s1.select('VH').rename('vh'),
        dw.select('trees').rename('trees'),
    ).float()


def month_list(y0, m0, y1, m1):
    out = []
    y, m = y0, m0
    while (y, m) <= (y1, m1):
        out.append((y, m)); m += 1
        if m == 13: y, m = y + 1, 1
    return out


def monthly(region, ym, kind):
    s = ee.Date.fromYMD(ym[0], ym[1], 1); f = ee.Filter.date(s, s.advance(1, 'month'))
    if kind == 'vv':
        c = s1_col(region, f).select('VV')
        return ee.Image(ee.Algorithms.If(c.size().gt(0), c.mean(), ee.Image.constant(0).updateMask(0))).rename('vv').float()
    if kind == 'p':
        c = dw_col(region, f).select('built')
        return ee.Image(ee.Algorithms.If(c.size().gt(0), c.mean(), ee.Image.constant(0).updateMask(0))).rename('p').float()
    if kind == 'ndvi':
        c = s2_col(region, f)
        return ee.Image(ee.Algorithms.If(c.size().gt(0), c.median().normalizedDifference(['B8', 'B4']),
                                         ee.Image.constant(0).updateMask(0))).rename('ndvi').float()
