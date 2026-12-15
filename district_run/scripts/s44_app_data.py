"""Data for the local human-check app: one record per patch with the rule's prediction, a confidence tier and
Claude's own visual label where Claude checked that place (run-1 / run-3 samples, matched within 40 m).
Output: dw_pilot/human_check/app/patches.json"""
import csv, json, math, os, collections
D = '/Users/karan/Desktop/Kerala/district_run/ernakulam/dw_pilot'; A = f'{D}/human_check/app'; os.makedirs(A, exist_ok=True)
S = list(csv.DictReader(open(f'{D}/human_check/human_check_sheet.csv')))
PA = {r['id']: r for r in csv.DictReader(open(f'{D}/final/patches_all.csv'))}
CL = []   # Claude labels with coordinates
for smp, lab in ((f'{D}/sample.csv', f'{D}/labels_claude.csv'), (f'{D}/run3/sample.csv', f'{D}/run3/labels_claude.csv')):
    L = {r['pid']: r for r in csv.DictReader(open(lab))}
    for r in csv.DictReader(open(smp)):
        if L[r['pid']]['label'] != 'UNC': CL.append((float(r['lon']), float(r['lat']), L[r['pid']]['label'], L[r['pid']]['note'], r['pid']))
def dist(a, b, c, d): return math.hypot((a - c) * 111320 * math.cos(math.radians(b)), (b - d) * 110540)
NAME = {'NEW': 'new building', 'CLR': 'cleared site / construction', 'NEAR': 'new building next to patch', 'VEG': 'trees cut / crop only', 'NC': 'no change', 'QUARRY': 'quarry', 'ROAD': 'new road'}
out = []
for r in S:
    p = PA[r['id']]; lon, lat = float(r['lon']), float(r['lat'])
    m = min(CL, key=lambda c: dist(lon, lat, c[0], c[1])); dm = dist(lon, lat, m[0], m[1])
    rise, feb, base = float(p['rise']), float(p['feb_rise']), float(p['base_2025'])
    tier = 'High' if (rise >= 0.25 and feb >= 0.25) else 'Medium' if rise >= 0.18 else 'Low'
    out.append(dict(id=r['id'], village=r['village'], lon=lon, lat=lat, area=int(float(r['area_m2'])), wb25=r['wayback_2025'], wb26=r['wayback_2026'],
                    wball=r['all_wayback_dates'], base=base, now=float(p['now_2026']), rise=rise, feb=feb, trees25=float(p['trees_2025']), trees26=float(p['trees_2026']),
                    rule='NEW BUILT-UP candidate', tier=tier,
                    claude=(m[2] if dm <= 40 else ''), claude_text=(NAME.get(m[2], m[2]) + (f' - {m[3]}' if m[3] else '') if dm <= 40 else ''), claude_ref=(m[4] if dm <= 40 else '')))
json.dump(out, open(f'{A}/patches.json', 'w'))
print('patches', len(out), 'with Claude label', sum(1 for o in out if o['claude']), collections.Counter(o['tier'] for o in out))
for t in ('High', 'Medium', 'Low'):
    R = [o for o in out if o['tier'] == t and o['claude']]
    if R: print(t, len(R), collections.Counter(o['claude'] for o in R))
