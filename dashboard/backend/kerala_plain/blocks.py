"""Fixed 300 m2 blocks (20 m E-W x 15 m N-S, UTM 43N; 300 blocks per 300 m grid cell).
A block is NEW BUILT-UP / CLR if >= 150 m2 (half) of it is covered by kept patches of that class (5 m sampling).
Input: out/two_class_patches.geojson (kept patches, p_new >= 0.48). Output: out/blocks.geojson, out/blocks_per_village.csv"""
import json, math, csv, collections, os
H = os.path.dirname(os.path.abspath(__file__))
src = open(f'{H}/aggregate.py').read(); NS = {}; exec(src[:src.index('# ---------------- units')], NS)
fwd, inv = NS['fwd'], NS['inv']
BW, BH, S, MIN = 20, 15, 5, 150
cov = collections.defaultdict(lambda: collections.Counter())      # (bx,by) -> {class: m2}
vil = collections.defaultdict(set)
for f in json.load(open(f'{H}/out/two_class_patches.geojson'))['features']:
    p = f['properties']; g = f['geometry']; cl = p['class2']
    polys = [g['coordinates']] if g['type'] == 'Polygon' else g['coordinates']
    for poly in polys:
        R = [[fwd(*q[:2]) for q in ring] for ring in poly]
        E = [(r[i], r[i+1]) for r in R for i in range(len(r)-1)]
        ys = [q[1] for r in R for q in r]
        y = math.floor(min(ys)/S)*S + S/2
        while y < max(ys):
            xs = sorted(x1 + (y-y1)*(x2-x1)/(y2-y1) for (x1, y1), (x2, y2) in E if (y1 > y) != (y2 > y))
            for a, b in zip(xs[0::2], xs[1::2]):
                x = math.ceil((a - S/2)/S)*S + S/2
                while x < b:
                    k = (int(x // BW), int(y // BH)); cov[k][cl] += S*S; vil[k].add(p['village_code']); x += S
            y += S
feats, per = [], collections.defaultdict(lambda: collections.Counter())
for (bx, by), c in cov.items():
    cls = max(c, key=c.get)
    if c[cls] < MIN: continue
    for v in vil[(bx, by)]: per[v][cls] += 1
    pts = [inv(bx*BW, by*BH), inv((bx+1)*BW, by*BH), inv((bx+1)*BW, (by+1)*BH), inv(bx*BW, (by+1)*BH)]
    feats.append({'type': 'Feature', 'geometry': {'type': 'Polygon', 'coordinates': [[[round(a, 6), round(b, 6)] for a, b in pts + pts[:1]]]},
                  'properties': {'block': f'{bx}_{by}', 'class': cls, 'cover_m2': c[cls], 'grid': f'{bx*BW//300}_{by*BH//300}', 'villages': sorted(vil[(bx, by)])}})
json.dump({'type': 'FeatureCollection', 'features': feats}, open(f'{H}/out/blocks.geojson', 'w'))
with open(f'{H}/out/blocks_per_village.csv', 'w', newline='') as fh:
    w = csv.writer(fh); w.writerow(['village_code', 'blocks_builtup', 'blocks_clr'])
    for v, c in sorted(per.items()): w.writerow([v, c['NEW_BUILTUP'], c['CLR']])
cnt = collections.Counter(f['properties']['class'] for f in feats)
print('blocks', dict(cnt), 'area ha', {k: v*300/1e4 for k, v in cnt.items()})
