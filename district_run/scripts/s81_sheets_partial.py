"""Build 10-card sheets from the s80 cards that are already ready (in s80 order). Usage: s81_sheets_partial.py <first_sheet_no> <n_sheets>"""
import json, os, csv, sys
from PIL import Image
O = '/Users/karan/Desktop/Kerala/district_run/ernakulam/combined_plain'; C = f'{O}/infill_check/full'; CD = f'{C}/cards'; SD = f'{C}/sheets'; os.makedirs(SD, exist_ok=True)
F = json.load(open(f'{O}/infill_patches.geojson'))['features']; done = set(json.load(open(f'{O}/infill_check/sample.json'))['ids'])
EX = {r['id']: int(r['existing']) for r in csv.DictReader(open(f'{O}/infill_openbuildings.csv'))}
ids = sorted([f['properties']['id'] for f in F if f['properties']['id'] not in done], key=lambda i: (EX.get(i, 0), i))
a, n = int(sys.argv[1]), int(sys.argv[2]); P = 290; cw, ch = 3 * P + 20, P + 58
ip = f'{C}/sheet_index.json'; idx = json.load(open(ip)) if os.path.exists(ip) else {}
for s in range(a, a + n):
    grp = ids[(s - 1) * 10: s * 10]
    if not grp or not all(os.path.exists(f'{CD}/{i}.jpg') for i in grp): print('not ready', s); break
    sh = Image.new('RGB', (2 * cw + 30, 5 * ch + 40), 'white')
    for k, i in enumerate(grp): sh.paste(Image.open(f'{CD}/{i}.jpg'), ((k % 2) * (cw + 30), (k // 2) * (ch + 8)))
    name = f'F{s:03d}'; sh.save(f'{SD}/{name}.jpg', quality=82); idx[name] = grp
json.dump(idx, open(ip, 'w')); print('sheets', sorted(idx)[-1] if idx else None)
