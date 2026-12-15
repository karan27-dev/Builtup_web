"""Combined pipeline check portal, Ernakulam plain units.  python3 server.py  ->  http://localhost:8770
Serves patches.json (built by s78), card images (id -> path map in cards_map.json), saves human labels to human_labels.json."""
import json, os, datetime, threading, sys
sys.path.insert(0, '/Users/karan/Desktop/Kerala/district_run/scripts')
import wb
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse, parse_qs
CAP = {}
POOL = ThreadPoolExecutor(24)
def captures(lon, lat):
    fx, fy = wb.txy(lon, lat, 17); x, y = int(fx // 256), int(fy // 256)
    key = (x, y)
    if key in CAP: return CAP[key]
    def probe(r):
        try:
            t = wb.S.get(f'{wb.TM}/{r[1]}/17/{y}/{x}', timeout=20).json()
            return (t.get('select') or [r[1]])[0] if t.get('data', [0])[0] else None
        except Exception: return None
    ids = sorted({i for i in POOL.map(probe, wb.PROBE) if i in wb.RID})
    def cap(i):
        try: return wb.capture(wb.RID[i], lon, lat), i
        except Exception: return None, i
    res = []
    for d, i in POOL.map(cap, ids):
        res.append({'d': d or wb.RID[i][0], 'rel': wb.RID[i][0], 'id': i})
    res.sort(key=lambda r: (r['rel']))
    CAP[key] = res
    return res
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
HERE = os.path.dirname(os.path.abspath(__file__)); LAB = os.path.join(HERE, 'human_labels.json'); lock = threading.Lock()
CM = json.load(open(os.path.join(HERE, 'cards_map.json')))
def load(): return json.load(open(LAB)) if os.path.exists(LAB) else {}
class H(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k): super().__init__(*a, directory=HERE, **k)
    def log_message(self, *a): pass
    def js(self, o):
        b = json.dumps(o).encode(); self.send_response(200); self.send_header('Content-Type', 'application/json'); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        if self.path.startswith('/api/captures'):
            q = parse_qs(urlparse(self.path).query)
            return self.js(captures(float(q['lon'][0]), float(q['lat'][0])))
        if self.path == '/api/data': return self.js({'patches': json.load(open(os.path.join(HERE, 'patches.json'))), 'labels': load()})
        if self.path.startswith('/cards/'):
            i = self.path[7:].replace('.jpg', ''); p = CM.get(i) or os.path.join(os.path.dirname(HERE), 'A_cards_extra', 'cards', i + '.jpg')
            if not p or not os.path.exists(p): self.send_response(404); self.end_headers(); return
            b = open(p, 'rb').read(); self.send_response(200); self.send_header('Content-Type', 'image/jpeg'); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b); return
        return super().do_GET()
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        with lock:
            L = load()
            if body.get('label'): L[body['id']] = dict(label=body['label'], notes=body.get('notes', ''), by=body.get('by', ''), at=datetime.datetime.now().isoformat(timespec='seconds'))
            else: L.pop(body['id'], None)
            json.dump(L, open(LAB, 'w'), indent=1)
            import csv
            with open(os.path.join(HERE, 'human_labels.csv'), 'w', newline='') as fh:
                w = csv.writer(fh); w.writerow(['id', 'human_label', 'notes', 'by', 'at'])
                for k, r in sorted(L.items()): w.writerow([k, r['label'], r.get('notes', ''), r.get('by', ''), r.get('at', '')])
        self.js({'ok': True})
if __name__ == '__main__':
    print('http://localhost:8770'); ThreadingHTTPServer(('127.0.0.1', 8770), H).serve_forever()
