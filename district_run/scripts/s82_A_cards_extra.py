"""Branch A unjudged patches. Wayback-only 3-date cards (2024 | 2025 | 2026) for the unlabelled Branch-B infill patches of the 53 plain units,
then 10-card contact sheets for the Claude visual check (RENO removal).
Order: new list (existing=0) first, then repaint list (existing=1). No Earth Engine needed.
Picks: 2024 = capture closest to 15 Feb 2024 in Dec 2023-Apr 2024 (else latest before Jun 2024)
       2025 = closest to 15 Feb 2025 in Dec 2024-Apr 2025 (else latest before May 2025)
       2026 = closest to 15 Feb 2026 in Dec 2025-Apr 2026 (else latest)
Out: combined_plain/infill_check/full/cards/<id>.jpg, sheets/F###.jpg, sheet_index.json, wayback_dates.csv"""
import json, os, csv, datetime, sys
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wb, functools, threading
_tl_cache = {}; _tl_lock = threading.Lock()
def cached_timeline(lon, lat):
    fx, fy = wb.txy(lon, lat, 17); k = (int(fx // 256), int(fy // 256))
    with _tl_lock:
        if k in _tl_cache: return _tl_cache[k]
    r = wb.timeline(lon, lat)
    with _tl_lock: _tl_cache[k] = r
    return r
O = '/Users/karan/Desktop/Kerala/district_run/ernakulam/combined_plain'; C = f'{O}/A_cards_extra'
CD = f'{C}/cards'; SD = f'{C}/sheets'; os.makedirs(CD, exist_ok=True); os.makedirs(SD, exist_ok=True)
HN = '/System/Library/Fonts/HelveticaNeue.ttc'; F1 = ImageFont.truetype(HN, 20, index=1); F2 = ImageFont.truetype(HN, 15)
import csv as _c
_judged = {r['id'] for r in _c.DictReader(open(f'{O}/branchA_scored_v2.csv')) if r['judged'] == 'True'}
F = [f for f in json.load(open(f'{O}/dw_patches.geojson'))['features'] if f['properties']['id'] not in _judged]
done = set()
EX = {}
todo = [f for f in F if f['properties']['id'] not in done]
todo.sort(key=lambda f: (EX.get(f['properties']['id'], 0), f['properties']['id']))
def cen(g):
    pts = [c for poly in g['coordinates'] for c in poly[0]] if g['type'] == 'MultiPolygon' else g['coordinates'][0]
    return sum(x for x, _ in pts) / len(pts), sum(y for _, y in pts) / len(pts)
def days(a, b): return abs((datetime.date.fromisoformat(a) - datetime.date.fromisoformat(b)).days)
def pick(tl, target, lo, hi, fallback_before):
    w = [t for t in tl if lo <= t[0] <= hi]
    if w: return min(w, key=lambda t: days(t[0], target)), False
    old = [t for t in tl if t[0] < fallback_before]
    return (old[-1] if old else None), True
P = 290
C24 = [r for r in wb.REL if '2024-01-01' <= r[0] <= '2024-12-31']
C25 = [r for r in wb.REL if '2025-01-01' <= r[0] <= '2025-12-31']
C26 = [r for r in wb.REL if '2026-01-01' <= r[0]]
_cap = {}; _capl = threading.Lock()
def capdate(rel, lon, lat):
    k = (rel[1], round(lon / 0.004), round(lat / 0.004))
    with _capl:
        if k in _cap: return _cap[k]
    try: d = wb.capture(rel, lon, lat)
    except Exception: d = None
    with _capl: _cap[k] = d
    return d
def choose(lon, lat, target, lo, hi, cands):
    seen = {}
    for rel in cands:
        d = capdate(rel, lon, lat)
        if d and d not in seen: seen[d] = rel
        if d and d > hi: break
    inwin = [(d, r) for d, r in seen.items() if lo <= d <= hi]
    if inwin: return min(inwin, key=lambda t: days(t[0], target)), False
    before = sorted((d, r) for d, r in seen.items() if d < lo)
    after = sorted((d, r) for d, r in seen.items() if d > hi)
    return (after[0] if after else (before[-1] if before else None)), True
def card(f):
    pr = f['properties']; g = f['geometry']; pid = pr['id']; fn = f'{CD}/{pid}.jpg'
    lon, lat = cen(g)
    if os.path.exists(fn): return None
    sel = [choose(lon, lat, '2024-02-15', '2023-12-01', '2024-04-30', C24),
           choose(lon, lat, '2025-02-15', '2024-12-01', '2025-04-30', C25),
           choose(lon, lat, '2026-02-15', '2025-12-01', '2026-04-30', C26)]
    im = Image.new('RGB', (3 * P + 20, P + 58), 'white'); d = ImageDraw.Draw(im)
    ex = EX.get(pid, 0)
    d.text((4, 2), pid, font=F1, fill=(214, 39, 40)); d.text((260, 6), f"{int(pr['area_m2'])} m²  {'[2023 OB: existing]' if ex else ''}", font=F2, fill=(60, 60, 60))
    for k, ((rel, fb), yr) in enumerate(zip(sel, ('2024', '2025', '2026'))):
        x = k * (P + 10)
        try:
            chip = wb.chip(rel[1], lon, lat, g, 18, size=P) if rel else Image.new('RGB', (P, P), (225, 225, 225))
        except Exception:
            chip = Image.new('RGB', (P, P), (225, 225, 225))
        im.paste(chip, (x, 28))
        d.text((x + 2, P + 32), f"{yr}: {rel[0] if rel else 'n/a'}{' *' if fb else ''}", font=F2, fill=(214, 39, 40) if fb or not rel else (11, 11, 11))
    im.save(fn, quality=84)
    return dict(id=pid, existing=ex, wb2024=sel[0][0][0] if sel[0][0] else '', wb2025=sel[1][0][0] if sel[1][0] else '', wb2026=sel[2][0][0] if sel[2][0] else '')
if __name__ == '__main__':
    print('patches to card', len(todo), 'new-list', sum(1 for f in todo if not EX.get(f['properties']['id'], 0)), flush=True)
    rows = []
    with ThreadPoolExecutor(12) as ex:
        for i, r in enumerate(ex.map(card, todo)):
            if r: rows.append(r)
            if i % 100 == 0: print('cards', i, flush=True)
    old = list(csv.DictReader(open(f'{C}/wayback_dates.csv'))) if os.path.exists(f'{C}/wayback_dates.csv') else []
    rows = old + rows
    if rows:
        w = csv.DictWriter(open(f'{C}/wayback_dates.csv', 'w'), fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    # sheets: 2 columns x 5 rows
    ids = [f['properties']['id'] for f in todo if os.path.exists(f"{CD}/{f['properties']['id']}.jpg")]
    cw, ch = 3 * P + 20, P + 58; idx = {}
    for s in range(0, len(ids), 10):
        sh = Image.new('RGB', (2 * cw + 30, 5 * ch + 40), 'white')
        for k, i in enumerate(ids[s:s + 10]):
            sh.paste(Image.open(f'{CD}/{i}.jpg'), ((k % 2) * (cw + 30), (k // 2) * (ch + 8)))
        name = f'F{s // 10 + 1:03d}'; sh.save(f'{SD}/{name}.jpg', quality=82); idx[name] = ids[s:s + 10]
    json.dump(idx, open(f'{C}/sheet_index.json', 'w'))
    print('done cards', len(ids), 'sheets', len(idx), flush=True)
