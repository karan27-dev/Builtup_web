"""Calibrate the 'not built' line for DW P(built) in Kerala plain villages.
Base = median of monthly mean DW built for Jan, Feb, Mar 2025. Random pixels stratified by base bin
(0-0.1, 0.1-0.2, 0.2-0.3, 0.3-0.4, 0.4-0.5, >=0.5), 12 per bin, over the 6 pilot villages.
Each pixel is shown BLIND (no value) on Esri Wayback Feb 2025 with its 10 m square outlined, for labelling ROOF / PAVED / NONE.
Output: dw_pilot/calib/points.csv, calib/sheet_XX.jpg"""
import ee, csv, os, random
from PIL import Image, ImageDraw, ImageFont
from concurrent.futures import ThreadPoolExecutor
from dr_common import *
import wb
init()
D = f'{ROOT}/district_run/ernakulam/dw_pilot/calib'; os.makedirs(D, exist_ok=True)
CODES = [627965, 627964, 627981, 627951, 627966, 627995]
V = ee.FeatureCollection(f'{ASSETS}/villages_ernakulam').filter(ee.Filter.inList('VILLAGE_CODE', CODES + [str(c) for c in CODES]))
g = V.geometry()
DW = ee.ImageCollection('GOOGLE/DYNAMICWORLD/V1')
def mb(y, m):
    s = ee.Date.fromYMD(y, m, 1); return DW.filterBounds(g).filterDate(s, s.advance(1, 'month')).select('built').mean()
base = ee.ImageCollection([mb(2025, m) for m in (1, 2, 3)]).median().rename('base')
bins = base.multiply(10).floor().min(5).int().rename('bin')
pts = base.addBands(bins).stratifiedSample(numPoints=12, classBand='bin', region=g, scale=10, projection='EPSG:32643', seed=11, geometries=True, tileScale=4)
pts = pts.map(lambda f: f.set('vname', V.filterBounds(f.geometry()).first().get('VILLAGE_NAME')))
P = pts.getInfo()['features']
REL = [r for r in wb.REL if r[0] <= '2025-03-31']
random.seed(3); random.shuffle(P)
HN = '/System/Library/Fonts/HelveticaNeue.ttc'; F = ImageFont.truetype(HN, 16, index=1); F2 = ImageFont.truetype(HN, 12)
def one(i, f):
    lon, lat = f['geometry']['coordinates']; cid = f'K{i:02d}'
    # the 10 m pixel square (UTM 43N grid) as a lon/lat polygon
    sq = ee.Geometry.Point([lon, lat]).transform('EPSG:32643', 1).coordinates().getInfo()
    x0, y0 = (sq[0] // 10) * 10, (sq[1] // 10) * 10
    ring = ee.Geometry.Polygon([[[x0, y0], [x0 + 10, y0], [x0 + 10, y0 + 10], [x0, y0 + 10], [x0, y0]]], 'EPSG:32643', False).transform('EPSG:4326', 0.01).coordinates().getInfo()
    geom = {'type': 'Polygon', 'coordinates': ring}
    tl = [x for x in wb.timeline(lon, lat) if x[0] <= '2025-03-31']
    rel = tl[-1] if tl else None
    im = wb.chip(rel[1], lon, lat, geom, 19, size=260) if rel else Image.new('RGB', (260, 260), (200, 200, 200))
    C = Image.new('RGB', (270, 300), 'white'); C.paste(im, (5, 24)); d = ImageDraw.Draw(C)
    d.text((6, 3), cid, font=F, fill=(11, 11, 11)); d.text((6, 286), f"Wayback {rel[0] if rel else 'none'}", font=F2, fill=(80, 80, 80))
    C.save(f'{D}/{cid}.jpg', quality=88)
    pr = f['properties']
    return dict(cid=cid, village=pr.get('vname'), lon=round(lon, 6), lat=round(lat, 6), base=round(pr['base'], 3), bin=pr['bin'], wayback=rel[0] if rel else '')
with ThreadPoolExecutor(12) as ex: rows = list(ex.map(lambda a: one(*a), enumerate(P, 1)))
w = csv.DictWriter(open(f'{D}/points.csv', 'w'), fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
for s in range(0, len(rows), 12):
    sh = Image.new('RGB', (4 * 270, 3 * 300), 'white')
    for k, r in enumerate(rows[s:s + 12]): sh.paste(Image.open(f"{D}/{r['cid']}.jpg"), ((k % 4) * 270, (k // 4) * 300))
    sh.save(f'{D}/sheet_{s // 12 + 1:02d}.jpg', quality=88)
print('points', len(rows), {b: sum(r['bin'] == b for r in rows) for b in range(6)})
