"""Check Wayback captures (Dec24-Apr25 and Dec25-Apr26) at 5 points per candidate village."""
import sys, json, csv
sys.path.insert(0, '/Users/karan/Desktop/Kerala/combined_pipeline/tools')
from concurrent.futures import ThreadPoolExecutor
import wayback_pick as K
C = [int(c) for c in sys.argv[1].split(',')]
G = {int(f['properties']['VILLAGE_CODE']): f for f in json.load(open('/Users/karan/Desktop/Kerala/kerala_villages.geojson'))['features']}
def pts(g):
    cs = [c for poly in (g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]) for c in poly[0]]
    xs, ys = [c[0] for c in cs], [c[1] for c in cs]; x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    return [(sum(xs)/len(xs), sum(ys)/len(ys))] + [(x0+(x1-x0)*a, y0+(y1-y0)*b) for a in (.35, .65) for b in (.35, .65)]
def one(code):
    f = G[code]; ok = 0; ds = []
    for lon, lat in pts(f['geometry']):
        (a, fa) = K.choose(lon, lat, '2025-02-15', '2024-12-01', '2025-04-30', K.C25)
        (b, fb) = K.choose(lon, lat, '2026-02-15', '2025-12-01', '2026-04-30', K.C26)
        good = a and b and not fa and not fb; ok += bool(good); ds.append(f"{a[0] if a else '-'}{'*' if fa else ''}/{b[0] if b else '-'}{'*' if fb else ''}")
    return code, f['properties']['VILLAGE_NAME'], ok, ds
w = csv.writer(sys.stdout); w.writerow(['code', 'village', 'pts_ok_of5', 'dates'])
with ThreadPoolExecutor(8) as ex:
    for r in ex.map(one, C): w.writerow([r[0], r[1], r[2], ' '.join(r[3])]); sys.stdout.flush()
