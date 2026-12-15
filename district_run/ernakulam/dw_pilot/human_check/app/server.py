"""Local human-check app for the DW pilot patches.
Run:  python3 server.py   then open http://localhost:8765
Labels are saved on every click to human_labels.json and ../human_check_sheet.csv (columns human_label, human_notes, checked_by)."""
import json, csv, os, datetime, threading, webbrowser
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
HERE = os.path.dirname(os.path.abspath(__file__)); HC = os.path.dirname(HERE)
LAB = os.path.join(HERE, 'human_labels.json'); SHEET = os.path.join(HC, 'human_check_sheet.csv')
lock = threading.Lock()
def load(): return json.load(open(LAB)) if os.path.exists(LAB) else {}
def write_sheet(labels):
    rows = list(csv.DictReader(open(SHEET)))
    for r in rows:
        l = labels.get(r['id']) or {}
        r['human_label'], r['human_notes'], r['checked_by'] = l.get('label', ''), l.get('notes', ''), l.get('by', '')
    w = csv.DictWriter(open(SHEET, 'w'), fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
class H(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k): super().__init__(*a, directory=HC, **k)
    def log_message(self, *a): pass
    def send_json(self, obj):
        b = json.dumps(obj).encode(); self.send_response(200); self.send_header('Content-Type', 'application/json'); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        if self.path in ('/', '/index.html'): self.path = '/app/index.html'
        if self.path == '/api/data':
            return self.send_json({'patches': json.load(open(os.path.join(HERE, 'patches.json'))), 'labels': load()})
        return super().do_GET()
    def do_POST(self):
        if self.path != '/api/label': self.send_response(404); self.end_headers(); return
        body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        with lock:
            labels = load()
            if body.get('label'):
                labels[body['id']] = dict(label=body['label'], notes=body.get('notes', ''), by=body.get('by', ''), at=datetime.datetime.now().isoformat(timespec='seconds'))
            else: labels.pop(body['id'], None)
            json.dump(labels, open(LAB, 'w'), indent=1); write_sheet(labels)
        self.send_json({'ok': True, 'n': len(labels)})
if __name__ == '__main__':
    port = 8765; srv = ThreadingHTTPServer(('127.0.0.1', port), H)
    print(f'Human-check app running: http://localhost:{port}   (Ctrl+C to stop)')
    threading.Timer(1.0, lambda: webbrowser.open(f'http://localhost:{port}')).start()
    srv.serve_forever()
