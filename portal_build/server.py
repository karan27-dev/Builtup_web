"""Local portal server:  python3.14 server.py  ->  http://localhost:8790
Serves portal/site and /api/captures?lon=&lat= : every distinct Esri Wayback capture at that spot
(probe of every release since 2023 at z17 + capture date from the metadata layer). Cached in portal/captures.json."""
import json, os, sys, threading
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse, parse_qs
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
sys.path.insert(0, '/Users/karan/Desktop/Kerala/combined_pipeline/tools')
import wb
SITE = '/Users/karan/Desktop/Kerala/portal/site'; CF = '/Users/karan/Desktop/Kerala/portal/captures.json'; PF = '/Users/karan/Desktop/Kerala/portal/pixel_labels.json'
CAP = json.load(open(CF)) if os.path.exists(CF) else {}
POOL = ThreadPoolExecutor(24); LOCK = threading.Lock()


def captures(lon, lat):
    fx, fy = wb.txy(lon, lat, 17); key = f'{int(fx // 256)},{int(fy // 256)}'
    if key in CAP: return CAP[key]
    x, y = key.split(',')
    def probe(r):
        try:
            t = wb.S.get(f'{wb.TM}/{r[1]}/17/{y}/{x}', timeout=20).json()
            return (t.get('select') or [r[1]])[0] if t.get('data', [0])[0] else None
        except Exception: return None
    ids = sorted({i for i in POOL.map(probe, wb.PROBE) if i in wb.RID})
    def cap(i):
        try: return wb.capture(wb.RID[i], lon, lat), i
        except Exception: return None, i
    seen = {}
    for d, i in POOL.map(cap, ids):
        d = d or wb.RID[i][0]
        if d not in seen: seen[d] = dict(d=d, rel=wb.RID[i][0], id=i)
    res = sorted(seen.values(), key=lambda r: r['d'])
    with LOCK:
        CAP[key] = res; json.dump(CAP, open(CF, 'w'))
    return res


class H(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k): super().__init__(*a, directory=SITE, **k)
    def log_message(self, *a): pass
    def do_GET(self):
        if self.path.startswith('/api/captures'):
            q = parse_qs(urlparse(self.path).query)
            b = json.dumps(captures(float(q['lon'][0]), float(q['lat'][0]))).encode()
            self.send_response(200); self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b); return
        if self.path.startswith('/api/pxlabels'):
            return self.js({k: v['cells'] for k, v in (json.load(open(PF)) if os.path.exists(PF) else {}).items()})
        return super().do_GET()

    def js(self, o):
        b = json.dumps(o).encode(); self.send_response(200); self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)

    def do_POST(self):
        """Pixel labels: body {name, id, cells: {"E,N": label}} -> portal/pixel_labels.json + .csv (i,j = floor(UTM43N E/sqrt(300)), floor(N/sqrt(300)): 300 m2 cell)."""
        if not self.path.startswith('/api/pxlabels'): self.send_response(404); self.end_headers(); return
        body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        with LOCK:
            P = json.load(open(PF)) if os.path.exists(PF) else {}
            if body.get('cells'): P[body['name']] = dict(id=body['id'], cells=body['cells'])
            else: P.pop(body['name'], None)
            json.dump(P, open(PF, 'w'), indent=0)
            with open(PF[:-5] + '.csv', 'w') as f:
                f.write('name,id,cell_i,cell_j,label\n')
                for nm, v in sorted(P.items()):
                    for k, lb in sorted(v['cells'].items()): f.write(f"{nm},{v['id']},{k},{lb}\n")
        self.js({'ok': True})


if __name__ == '__main__':
    print('http://localhost:8790', flush=True)
    ThreadingHTTPServer(('127.0.0.1', 8790), H).serve_forever()
