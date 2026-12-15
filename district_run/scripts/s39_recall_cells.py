"""Unbiased evaluation cells: 3 random 300 m x 300 m cells per pilot village, each split into 9 blocks of 100 m.
Truth: blind labelling of each block on Esri Wayback (latest capture <= Mar 2025 vs latest capture) - NEW roof / CLR site / NONE.
Prediction: block contains >= 1 run-3 confirmed pixel (stored, NOT drawn on the images).
Output: dw_pilot/eval/cells.csv (block predictions), eval/cell_XX.jpg"""
import ee, csv, os, math
from PIL import Image, ImageDraw, ImageFont
from dr_common import *
import wb
from s36_run3 import run, VIL
init()
O = f'{ROOT}/district_run/ernakulam/dw_pilot/eval'; os.makedirs(O, exist_ok=True)
V = ee.FeatureCollection(f'{ASSETS}/villages_ernakulam')
HN = '/System/Library/Fonts/HelveticaNeue.ttc'; F = ImageFont.truetype(HN, 20, index=1); F2 = ImageFont.truetype(HN, 15, index=1)
rows = []; k = 0
for code, name in VIL.items():
    g, conf, pend, *_ = run(code)
    inner = g.buffer(-200, 10)
    pts = ee.FeatureCollection.randomPoints(inner, 3, 5).geometry().transform('EPSG:32643', 1).coordinates().getInfo()
    for x, y in pts:
        k += 1; cid = f'C{k:02d}'
        x0, y0 = round(x - 150), round(y - 150)
        blocks = []
        for i in range(3):          # rows top->bottom: A, B, C
            for j in range(3):      # cols left->right: 1, 2, 3
                bx, by = x0 + j * 100, y0 + (2 - i) * 100
                blocks.append(ee.Feature(ee.Geometry.Polygon([[[bx, by], [bx + 100, by], [bx + 100, by + 100], [bx, by + 100], [bx, by]]], 'EPSG:32643', False),
                                     {'block': f'{"ABC"[i]}{j + 1}'}))
        fc = ee.FeatureCollection(blocks)
        res = ee.Image.cat([conf.rename('conf'), pend.rename('pend')]).unmask(0).reduceRegions(fc, ee.Reducer.sum(), 10, crs='EPSG:32643').getInfo()['features']
        ll = fc.map(lambda f: f.transform('EPSG:4326', 0.01)).getInfo()['features']
        geoms = {f['properties']['block']: f['geometry'] for f in ll}
        for f in res:
            p = f['properties']; rows.append(dict(cell=cid, village=name, block=p['block'], conf_px=round(p['conf']), pend_px=round(p['pend'])))
        cen = ee.Geometry.Point([x, y], 'EPSG:32643').transform('EPSG:4326', 0.01).coordinates().getInfo(); lon, lat = cen
        tl = wb.timeline(lon, lat); bef = [t for t in tl if t[0] <= '2025-03-31']; bef = bef[-1] if bef else (tl[0] if tl else None); aft = tl[-1] if tl else None
        grid = {'type': 'MultiPolygon', 'coordinates': [geoms[b]['coordinates'] for b in sorted(geoms)]}
        S = Image.new('RGB', (2 * 560 + 30, 640), 'white'); d = ImageDraw.Draw(S)
        d.text((10, 6), f'{cid}  {name}   lon, lat {lon:.5f}, {lat:.5f}   300 m cell, 100 m blocks', font=F, fill=(11, 11, 11))
        for n, rel in enumerate((bef, aft)):
            im = wb.chip(rel[1], lon, lat, grid, 18, size=560) if rel else Image.new('RGB', (560, 560), (200, 200, 200))
            dd = ImageDraw.Draw(im)
            for b, gg in geoms.items():
                pts_ = [wb.txy(a, c, 18) for a, c in gg['coordinates'][0]]; cx0, cy0 = wb.txy(lon, lat, 18)
                mx = min(p[0] for p in pts_) - cx0 + 280; my = min(p[1] for p in pts_) - cy0 + 280
                dd.text((mx + 4, my + 3), b, font=F2, fill=(255, 230, 0))
            S.paste(im, (10 + n * 580, 40)); d.text((12 + n * 580, 604), f"{'Before' if n == 0 else 'After'}: Wayback {rel[0] if rel else 'n/a'}", font=F2, fill=(60, 60, 60))
        S.save(f'{O}/{cid}.jpg', quality=88); print(cid, name, bef[0] if bef else None, aft[0] if aft else None, flush=True)
w = csv.DictWriter(open(f'{O}/cells.csv', 'w'), fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
