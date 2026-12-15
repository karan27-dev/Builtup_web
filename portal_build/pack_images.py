"""Pack portal/site/img/<ABBR>-*.jpg into portal/site/pack/<ABBR>-<BRANCH>.json  {name_yy: dataURI} (one file per village)."""
import os, json, base64, collections
S = '/Users/karan/Desktop/Kerala/portal/site'; os.makedirs(f'{S}/pack', exist_ok=True)
G = collections.defaultdict(dict)
for f in sorted(os.listdir(f'{S}/img')):
    if f.endswith('.jpg'):
        G['-'.join(f.split('-')[:2])][f[:-4]] = 'data:image/jpeg;base64,' + base64.b64encode(open(f'{S}/img/{f}', 'rb').read()).decode()
for a, d in G.items(): json.dump(d, open(f'{S}/pack/{a}.json', 'w'))
print({a: len(d) for a, d in G.items()})
