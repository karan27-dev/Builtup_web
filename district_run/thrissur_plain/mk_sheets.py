"""Next N review sheets (10 cards each) from existing cards not yet labelled. usage: mk_sheets.py N"""
import os, sys, json, csv
from PIL import Image
D = os.path.dirname(os.path.abspath(__file__)); CD = f'{D}/cards_check/cards'; SD = f'{D}/review'; os.makedirs(SD, exist_ok=True)
lab = {r['id'] for r in csv.DictReader(open(f'{D}/claude_labels.csv'))} if os.path.exists(f'{D}/claude_labels.csv') else set()
idx = json.load(open(f'{SD}/index.json')) if os.path.exists(f'{SD}/index.json') else {}
queued = {i for v in idx.values() for i in v}
ids = sorted(f[:-4] for f in os.listdir(CD) if f.endswith('.jpg') and f[:-4] not in lab and f[:-4] not in queued)
n = int(sys.argv[1]); k = len(idx); out = []
for s in range(0, min(len(ids), n * 10), 10):
    grp = ids[s:s + 10]; im = Image.open(f'{CD}/{grp[0]}.jpg'); w, h = im.size
    S = Image.new('RGB', (2 * w + 20, 5 * h), 'white')
    for j, i in enumerate(grp): S.paste(Image.open(f'{CD}/{i}.jpg'), ((j % 2) * (w + 20), (j // 2) * h))
    k += 1; name = f'T{k:03d}'; S.save(f'{SD}/{name}.jpg', quality=82); idx[name] = grp; out.append(name)
json.dump(idx, open(f'{SD}/index.json', 'w')); print(out, 'remaining unqueued', len(ids) - sum(len(idx[o]) for o in out))
