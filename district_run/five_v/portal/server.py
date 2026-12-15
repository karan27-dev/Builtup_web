"""plain_model Wayback compare portal (one village).  python3 server.py  ->  http://localhost:8780
Serves data.json, card images from ../cards, real Wayback captures per location, and saves label corrections to corrections.json."""
import json, os, sys, csv, datetime, threading
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse, parse_qs
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), 'scripts'))
import wb
CF = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'captures.json')
CAP = {tuple(map(int, k.split(','))): v for k, v in json.load(open(CF)).items()} if os.path.exists(CF) else {}; POOL = ThreadPoolExecutor(24); lock = threading.Lock(); COR = os.path.join(HERE, 'corrections.json')


def captures(lon, lat):
    fx, fy = wb.txy(lon, lat, 17); x, y = int(fx // 256), int(fy // 256)
    if (x, y) in CAP: return CAP[(x, y)]
    def probe(r):
        try:
            t = wb.S.get(f'{wb.TM}/{r[1]}/17/{y}/{x}', timeout=20).json()
            return (t.get('select') or [r[1]])[0] if t.get('data', [0])[0] else None
        except Exception: return None
    ids = sorted({i for i in POOL.map(probe, wb.PROBE) if i in wb.RID})
    def cap(i):
        try: return wb.capture(wb.RID[i], lon, lat), i
        except Exception: return None, i
    res = sorted(({'d': d or wb.RID[i][0], 'rel': wb.RID[i][0], 'id': i} for d, i in POOL.map(cap, ids)), key=lambda r: r['rel'])
    CAP[(x, y)] = res; return res


def load(): return json.load(open(COR)) if os.path.exists(COR) else {}


class H(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k): super().__init__(*a, directory=HERE, **k)
    def log_message(self, *a): pass
    def js(self, o):
        b = json.dumps(o).encode(); self.send_response(200); self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        if self.path.startswith('/api/captures'):
            q = parse_qs(urlparse(self.path).query); return self.js(captures(float(q['lon'][0]), float(q['lat'][0])))
        if self.path == '/api/corrections': return self.js(load())
        if self.path.startswith('/cards/'):
            p = os.path.join(os.path.dirname(HERE), 'cards', os.path.basename(self.path))
            if not os.path.exists(p): self.send_response(404); self.end_headers(); return
            b = open(p, 'rb').read(); self.send_response(200); self.send_header('Content-Type', 'image/jpeg')
            self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b); return
        return super().do_GET()
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        with lock:
            C = load()
            if body.get('label'): C[body['id']] = dict(label=body['label'], at=datetime.datetime.now().isoformat(timespec='seconds'))
            else: C.pop(body['id'], None)
            json.dump(C, open(COR, 'w'), indent=1)
            with open(os.path.join(HERE, 'corrections.csv'), 'w', newline='') as fh:
                w = csv.writer(fh); w.writerow(['id', 'label', 'at']); [w.writerow([k, v['label'], v['at']]) for k, v in sorted(C.items())]
        self.js({'ok': True})


if __name__ == '__main__':
    def warm():  # prefetch Wayback captures for every patch so switching is instant
        PS = json.load(open(os.path.join(HERE, 'data.json')))['patches']
        def one(p):
            try: captures(p['lon'], p['lat'])
            except Exception: pass
            with lock: json.dump({f'{a},{b}': v for (a, b), v in CAP.items()}, open(CF, 'w'))
        list(ThreadPoolExecutor(4).map(one, PS))
        json.dump({f'{a},{b}': v for (a, b), v in CAP.items()}, open(CF, 'w')); print('captures cached', len(CAP), flush=True)
    threading.Thread(target=warm, daemon=True).start()
    print('http://localhost:8780'); ThreadingHTTPServer(('127.0.0.1', 8780), H).serve_forever()
