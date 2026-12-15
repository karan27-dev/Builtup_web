"""Kerala built-up dashboard backend (stdlib only, no pip installs).

Runs the combined pipeline (Branch A: DW rule + L1, Branch B: infill brightness + OB 2023) from
../../combined_pipeline/pipeline as a background job for the villages picked in the UI.

Start:
  export GEE_PROJECT=<company project>        # or GEE_AUTH=key (Sylithe service key)
  /opt/homebrew/opt/python@3.14/bin/python3.14 server.py        # http://localhost:8800

API
  GET  /api/health                      python, GEE env, pipeline path
  GET  /api/districts                   14 districts -> villages (code, name, taluk, area, named, last_run)
  GET  /api/village/<code>              village polygon (GeoJSON Feature)
  GET  /api/district/<name>/outline     all polygons of a district (light outline layer)
  POST /api/run   {"codes":[..], "cutoff":0.5}   -> {"job": id}
  GET  /api/jobs                        recent jobs
  GET  /api/jobs/<id>                   status, current step, log tail
  GET  /api/results?codes=1,2           latest results per village (patches GeoJSON + summary + funnel)
"""
import re, json, os, sys, csv, time, uuid, threading, subprocess, mimetypes, math, datetime, urllib.request, urllib.parse
from concurrent.futures import ThreadPoolExecutor
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
PIPE = os.path.join(ROOT, 'combined_pipeline', 'pipeline')
GJ_PATH = os.path.join(ROOT, 'combined_pipeline', 'data', 'kerala_villages.geojson')
RUNS = os.path.join(HERE, 'runs')
DIST = os.path.join(HERE, '..', 'frontend', 'dist')
PY = os.environ.get('PIPE_PYTHON') or (sys.executable if not os.path.exists('/opt/homebrew/opt/python@3.14/bin/python3.14') else '/opt/homebrew/opt/python@3.14/bin/python3.14')
WEB = os.environ.get('WEB_READONLY') == '1'      # hosted (Render): no pipeline runs from the web
if os.environ.get('GEE_SERVICE_KEY'):            # hosted: service-key JSON comes from a secret env var, never from git
    _kp = os.path.join(os.environ.get('TMPDIR', '/tmp'), 'gee-service-key.json')
    open(_kp, 'w').write(os.environ['GEE_SERVICE_KEY'])
    os.environ['GEE_KEY'] = _kp; os.environ['GEE_AUTH'] = 'key'
PORT = int(os.environ.get('PORT', 8800))
os.makedirs(RUNS, exist_ok=True)

STEPS = [
    ('p1', 'Branch A · DW rule', ['p1_dw_rule.py']),
    ('p2', 'Branch B · infill rule', ['p2_infill_rule.py']),
    ('p2c', 'Branch C · bare → building (test)', ['p2c_bare_rule.py']),
    ('p3a', 'Branch A · features', ['p3_features.py', 'dw']),
    ('p3b', 'Branch B · features', ['p3_features.py', 'infill']),
    ('p4', 'Branch B · Open Buildings 2023', ['p4_openbuildings.py']),
    ('p5', 'L1 scoring + combine', ['p5_score_combine.py']),
]

# ---------------- villages ----------------
GJ = json.load(open(GJ_PATH))
BY_CODE = {}
for f in GJ['features']:
    BY_CODE.setdefault(int(f['properties']['VILLAGE_CODE']), f)

TERRAIN = {}   # village_code -> (terrain, median slope deg), from pan_kerala/kerala_villages_terrain.csv
try:
    for r in csv.DictReader(open(os.path.join(ROOT, 'pan_kerala', 'kerala_villages_terrain.csv'))):
        TERRAIN[int(r['village_code'])] = (r['terrain'], round(float(r['median_slope_deg'] or 0), 1))
except Exception as e:
    print('terrain csv not loaded:', e)

INDEX_PATH = os.path.join(RUNS, 'index.json')   # village_code -> latest finished job id
LOCK = threading.Lock()
JOBS = {}


def load_index():
    try:
        return json.load(open(INDEX_PATH))
    except Exception:
        return {}


def save_index(ix):
    json.dump(ix, open(INDEX_PATH, 'w'), indent=1)


def districts():
    ix = load_index()
    out = {}
    for code, f in BY_CODE.items():
        p = f['properties']
        d = p.get('DISTRICT_NAME') or 'Unknown'
        name = p.get('VILLAGE_NAME')
        out.setdefault(d, []).append(dict(code=code, name=name or f'Town {code}', named=bool(name),
                                          taluk=p.get('SUB_DISTRICT_NAME'), area_km2=round(p.get('AREA_KM2') or 0, 2),
                                          last_run=ix.get(str(code)),
                                          terrain=TERRAIN.get(code, (None, None))[0], slope=TERRAIN.get(code, (None, None))[1]))
    return [dict(name=d, villages=sorted(v, key=lambda x: (not x['named'], x['name'])),
                 n_named=sum(x['named'] for x in v), n_total=len(v),
                 terrain={t: sum(1 for x in v if x['named'] and x['terrain'] == t) for t in ('plain', 'rolling', 'hilly')},
                 terrain_all={t: sum(1 for x in v if x['terrain'] == t) for t in ('plain', 'rolling', 'hilly')})
            for d, v in sorted(out.items())]


# ---------------- jobs ----------------
def job_file(jid):
    return os.path.join(RUNS, jid, 'job.json')


def save_job(j):
    json.dump(j, open(job_file(j['id']), 'w'), indent=1)


GEE_KEYS = {   # extra Earth Engine service keys a job may use (default = GEE_KEY env / Sylithe chm-chhelu key)
    'chm-chhelu': '/Users/karan/Desktop/sylithe/backend/gee-key.json',
    'syltihe': '/Users/karan/Desktop/sylithe/backend/syltihe-842dde9b2636.json',
    'kerala-buildup': 'project:gmp-demo-project-393576348',   # user's own EE login, project "Kerala Build-up"
    'my-first-project': 'project:project-2485c0af-0bae-45be-b0c',   # user's own EE login, "My First Project"
}
try:   # more projects can be added later without a restart
    GEE_KEYS.update(json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'gee_keys.json'))))
except Exception:
    pass


def gee_env(k):
    if not k:
        return {}
    if k.startswith('project:'):
        return {'GEE_AUTH': '', 'GEE_PROJECT': k.split(':', 1)[1]}
    return {'GEE_KEY': k}


def run_job(j):
    out = os.path.join(RUNS, j['id'])
    log = open(os.path.join(out, 'log.txt'), 'a')
    env = dict(os.environ, VILLAGES=','.join(map(str, j['codes'])), OUT_DIR=out, CUTOFF=str(j['cutoff']),
               **gee_env(j.get('gee_key')),
               P3_THREADS=os.environ.get('P3_THREADS', '4'), PYTHONUNBUFFERED='1')
    j['status'] = 'running'; save_job(j)
    for key, label, args in STEPS:
        if key == 'p4' and not has_feats(out, 'infill_patches.geojson'):
            write_empty_csv(os.path.join(out, 'infill_openbuildings.csv'), ['id', 'ob_any', 't_presence', 'existing'])
            j['steps'][key] = 'skipped'; save_job(j); continue
        if key in ('p3a', 'p3b'):
            src = 'dw_patches.geojson' if key == 'p3a' else 'infill_patches.geojson'
            if not has_feats(out, src):
                j['steps'][key] = 'skipped'; save_job(j); continue
        j['step'] = key; j['steps'][key] = 'running'; save_job(j)
        log.write(f'\n===== {label} =====\n'); log.flush()
        t0 = time.time()
        p = subprocess.Popen([PY] + args, cwd=PIPE, env=env, stdout=log, stderr=subprocess.STDOUT)
        j['pid'] = p.pid; save_job(j)
        rc = p.wait()
        j['times'][key] = round(time.time() - t0, 1)
        if rc != 0:
            # p5 fails when both branches are empty: treat as a valid "zero patches" result
            if key == 'p5' and not has_feats(out, 'dw_patches.geojson') and not has_feats(out, 'infill_patches.geojson'):
                j['steps'][key] = 'done'; break
            j['steps'][key] = 'failed'; j['status'] = 'failed'; j['error'] = f'{label} exited {rc}'
            j['ended'] = time.time(); save_job(j); log.close(); return
        j['steps'][key] = 'done'; save_job(j)
    j['status'] = 'done'; j['step'] = None; j['ended'] = time.time(); save_job(j); log.close()
    with LOCK:
        ix = load_index()
        for c in j['codes']:
            ix[str(c)] = j['id']
        save_index(ix)


def has_feats(out, name):
    try:
        return len(json.load(open(os.path.join(out, name)))['features']) > 0
    except Exception:
        return False


def write_empty_csv(path, cols):
    with open(path, 'w') as fh:
        csv.writer(fh).writerow(cols)


def start_job(codes, cutoff, gee_key=None):
    jid = time.strftime('%Y%m%d-%H%M%S') + '-' + uuid.uuid4().hex[:4]
    os.makedirs(os.path.join(RUNS, jid))
    names = [BY_CODE[c]['properties'].get('VILLAGE_NAME') or f'Town {c}' for c in codes]
    j = dict(id=jid, codes=codes, names=names, cutoff=cutoff, gee_key=gee_key, status='queued', step=None, created=time.time(),
             steps={k: 'pending' for k, _, _ in STEPS}, times={}, labels={k: l for k, l, _ in STEPS})
    save_job(j)
    threading.Thread(target=run_job, args=(j,), daemon=True).start()
    return j


def read_job(jid):
    j = json.load(open(job_file(jid)))
    try:
        lines = open(os.path.join(RUNS, jid, 'log.txt')).read().splitlines()
        j['log'] = lines[-40:]
    except Exception:
        j['log'] = []
    return j


def list_jobs():
    out = []
    for d in sorted(os.listdir(RUNS), reverse=True)[:30]:
        if os.path.exists(job_file(d)):
            j = json.load(open(job_file(d)))
            out.append({k: j.get(k) for k in ('id', 'codes', 'names', 'status', 'step', 'created', 'ended', 'cutoff')})
    return out


def read_csv(path):
    try:
        return list(csv.DictReader(open(path)))
    except Exception:
        return []


def results(codes):
    ix = load_index()
    feats, cands, summary, funnel, jobs = [], [], [], [], {}
    for c in codes:
        jid = ix.get(str(c))
        if not jid:
            continue
        jobs.setdefault(jid, []).append(c)
    for jid, cs in jobs.items():
        out = os.path.join(RUNS, jid); want = set(cs)
        try:
            for f in json.load(open(os.path.join(out, 'combined_patches.geojson')))['features']:
                if int(f['properties']['village_code']) in want:
                    f['properties']['job'] = jid
                    feats.append(f)
        except Exception:
            pass
        try:   # Branch C (TEST): bare / construction site -> building, with visual labels if present
            lab = {r['id']: r['label'] for r in read_csv(os.path.join(out, 'bare_check', 'claude_labels.csv'))}
            for f in json.load(open(os.path.join(out, 'bare_patches.geojson')))['features']:
                if int(f['properties']['village_code']) in want and f['properties'].get('final_class') == 'NEW_BARE':
                    f['properties']['visual_label'] = lab.get(f['properties']['id'])
                    f['properties']['job'] = jid
                    feats.append(f)
        except Exception:
            pass
        try:   # stage-1 candidate COUNT only (not drawn on the map)
            for f in json.load(open(os.path.join(out, 'infill_candidates.geojson')))['features']:
                if int(f['properties']['village_code']) in want:
                    cands.append(1)
        except Exception:
            pass
        summary += [dict(r, job=jid) for r in read_csv(os.path.join(out, 'village_summary.csv')) if int(r['village_code']) in want]
        funnel += [dict(r, job=jid) for r in read_csv(os.path.join(out, 'dw_funnel.csv')) if int(r['village_code']) in want]
    return dict(patches={'type': 'FeatureCollection', 'features': feats},
                n_candidates=len(cands),
                summary=summary, funnel=funnel, jobs=jobs)


# ---------------- Esri Wayback ----------------
WB_CFG = 'https://s3-us-west-2.amazonaws.com/config.maptiles.arcgis.com/waybackconfig.json'
WB_TM = 'https://wayback.maptiles.arcgis.com/arcgis/rest/services/World_Imagery/MapServer/tilemap'
_WB = {}
WB_CACHE = os.path.join(RUNS, 'wayback_cache_v2.json')
WB_AFTER_ID = int(os.environ.get('WB_AFTER_ID', 10842))   # Wayback 2026-05-28 release (fixed 'after' layer)


def _get(url, timeout=30):
    r = urllib.request.Request(url, headers={'User-Agent': 'geo-research-client/1.0'})
    return json.load(urllib.request.urlopen(r, timeout=timeout))


def wb_releases():
    """All Wayback releases (id, release date, XYZ tile url, metadata url), oldest first."""
    if 'rel' not in _WB:
        cfg = _get(WB_CFG, 60); out = []
        for k, v in cfg.items():
            m = re.search(r'\d{4}-\d{2}-\d{2}', v.get('itemTitle', ''))
            if m:
                out.append(dict(id=int(k), release=m.group(), meta=v['metadataLayerUrl'].rstrip('/'),
                                url=v['itemURL'].replace('{level}', '{z}').replace('{row}', '{y}').replace('{col}', '{x}')))
        _WB['rel'] = sorted(out, key=lambda r: r['release'])
    return _WB['rel']


def wb_capture(rel, lon, lat):
    for lyr in (4, 5, 6, 3):     # 30 cm, 60 cm, 1.2 m, ...
        try:
            q = _get(f"{rel['meta']}/{lyr}/query?" + urllib.parse.urlencode(dict(
                geometry=f'{lon},{lat}', geometryType='esriGeometryPoint', inSR=4326, spatialRel='esriSpatialRelIntersects',
                outFields='SRC_DATE2,SRC_RES', returnGeometry='false', f='json')))
            if q.get('features'):
                a = q['features'][0]['attributes']
                return datetime.datetime.fromtimestamp(a['SRC_DATE2'] / 1000, datetime.UTC).strftime('%Y-%m-%d'), a.get('SRC_RES')
        except Exception:
            pass
    return None, None


def wb_point(lon, lat):
    """Distinct Wayback captures at a point. before = captures dated 2024-07..2025-12, after = captures dated 2026+
    (newest first is the default 'after'; falls back to the newest capture if no 2026 image exists yet)."""
    rels = wb_releases(); latest = rels[-1]['id']
    key = f'{round(lon, 4)},{round(lat, 4)}@{latest}'
    try:
        cache = json.load(open(WB_CACHE))
    except Exception:
        cache = {}
    if key in cache:
        return cache[key]
    n = 2 ** 17; x = int((lon + 180) / 360 * n); y = int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n)
    rel = [r for r in rels if r['release'] >= '2024-07-01']
    byid = {r['id']: r for r in rels}

    def probe(r):
        try:
            t = _get(f"{WB_TM}/{r['id']}/17/{y}/{x}", 20)
            return (t.get('select') or [r['id']])[0] if t.get('data', [0])[0] else None
        except Exception:
            return None
    with ThreadPoolExecutor(16) as ex:
        ids = {i for i in ex.map(probe, rel) if i in byid}
    with ThreadPoolExecutor(8) as ex:
        caps = list(ex.map(lambda i: (i, *wb_capture(byid[i], lon, lat)), ids))
    seen, allc = set(), []
    for i, d, res in sorted(caps, key=lambda c: (c[1] or '', -c[0])):
        if d and d not in seen:
            seen.add(d); r = byid[i]
            allc.append(dict(id=i, capture=d, release=r['release'], res=res, url=r['url']))
    before = [c for c in allc if '2024-07-01' <= c['capture'] < '2026-01-01']
    after_l = [c for c in allc if c['capture'] >= '2026-01-01']
    after = after_l[-1] if after_l else (allc[-1] if allc else dict(id=latest, release=rels[-1]['release'], capture=None, res=None, url=rels[-1]['url']))
    out = dict(before=before, after=after, after_list=after_l, lon=lon, lat=lat, latest_release=rels[-1]['release'])
    cache[key] = out
    json.dump(cache, open(WB_CACHE, 'w'))
    return out


def wb_timeline(code):
    f = BY_CODE[code]; g = f['geometry']
    pts = [p for poly in (g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]) for p in poly[0]]
    return wb_point((min(p[0] for p in pts) + max(p[0] for p in pts)) / 2, (min(p[1] for p in pts) + max(p[1] for p in pts)) / 2)


# ---------------- Sentinel tiles from Earth Engine ----------------
_EE = {'ok': False}
_TILES = {}   # layer -> (url, created)


def ee_init():
    if _EE['ok']:
        return
    sys.path.insert(0, PIPE)
    from config import init as _init   # same auth as the pipeline (GEE_PROJECT or GEE_AUTH=key)
    _init(); _EE['ok'] = True


def sentinel_tiles(layer):
    """layer: s2_2025 | s2_2026 | s1_2025 | s1_2026  (Jan-Mar composites over Kerala). Returns an XYZ url."""
    hit = _TILES.get(layer)
    if hit and time.time() - hit[1] < 4 * 3600:
        return hit[0]
    ee_init()
    import ee
    kind, y = layer.split('_'); y = int(y)
    ker = ee.Geometry.Rectangle([74.8, 8.2, 77.5, 12.9])
    a, b = f'{y}-01-01', f'{y}-04-01'
    if kind == 's2':
        csp = ee.ImageCollection('GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED')
        img = (ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED').filterBounds(ker).filterDate(a, b).linkCollection(csp, ['cs_cdf'])
               .map(lambda i: i.updateMask(i.select('cs_cdf').gte(0.6))).median())
        vis = dict(bands=['B4', 'B3', 'B2'], min=0, max=2600, gamma=1.15)
    else:
        img = (ee.ImageCollection('COPERNICUS/S1_GRD').filterBounds(ker).filterDate(a, b).filter(ee.Filter.eq('instrumentMode', 'IW'))
               .filter(ee.Filter.listContains('transmitterReceiverPolarisation', 'VV')).select('VV').mean())
        vis = dict(min=-20, max=2)
    url = img.getMapId(vis)['tile_fetcher'].url_format
    _TILES[layer] = (url, time.time())
    return url


# ---------------- eval (visual check) ----------------
import eval_imagery
EVAL = eval_imagery.Store(RUNS)
_GEOM = {}


def patch_geom(job, pid):
    if job not in _GEOM:
        g = {}
        for fn in ('combined_patches.geojson', 'bare_patches.geojson'):
            try:
                for f in json.load(open(os.path.join(RUNS, job, fn)))['features']:
                    g[f['properties']['id']] = f['geometry']
            except Exception:
                pass
        _GEOM[job] = g
    return _GEOM[job].get(pid)


# ---------------- http ----------------
class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, obj, code=200):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(b)))
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers(); self.wfile.write(b)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.send_header('Access-Control-Allow-Methods', 'GET,POST,OPTIONS')
        self.end_headers()

    def do_GET(self):
        u = urlparse(self.path); p = u.path.rstrip('/'); q = parse_qs(u.query)
        try:
            if p == '/api/health':
                return self.send(dict(ok=True, python=PY, pipeline=PIPE, gee_project=os.environ.get('GEE_PROJECT'),
                                      gee_auth=os.environ.get('GEE_AUTH') or 'user', villages=len(BY_CODE)))
            if p == '/api/districts':
                return self.send(districts())
            if p.startswith('/api/village/'):
                f = BY_CODE.get(int(p.split('/')[-1]))
                return self.send(f) if f else self.send({'error': 'not found'}, 404)
            if p.startswith('/api/district/') and p.endswith('/outline'):
                d = p.split('/')[3].replace('%20', ' ').lower()
                fs = [{'type': 'Feature', 'geometry': f['geometry'],
                       'properties': {'code': c, 'name': f['properties'].get('VILLAGE_NAME') or f'Town {c}'}}
                      for c, f in BY_CODE.items() if (f['properties'].get('DISTRICT_NAME') or '').lower() == d]
                return self.send({'type': 'FeatureCollection', 'features': fs})
            if p == '/api/wayback/releases':
                return self.send([r for r in wb_releases() if r['release'] >= '2025-01-01'])
            if p == '/api/wayback/point':
                return self.send(wb_point(float(q['lon'][0]), float(q['lat'][0])))
            if p.startswith('/api/wayback/timeline/'):
                return self.send(wb_timeline(int(p.split('/')[-1])))
            if p == '/api/eval/labels':
                return self.send(EVAL.labels)
            if p.startswith('/api/eval/pair/'):
                _, _, _, _, job, pid = p.split('/')
                g = patch_geom(job, pid)
                return self.send(EVAL.pair(f'{job}__{pid}', g)) if g else self.send({'error': 'no patch'}, 404)
            if p.startswith('/api/eval/chip/'):
                _, _, _, _, job, pid, side = p.split('/')
                g = patch_geom(job, pid)
                if not g or side not in ('before', 'after'):
                    return self.send({'error': 'no patch'}, 404)
                ee_init()   # S2 fallback needs Earth Engine
                path, _ = EVAL.chip(f'{job}__{pid}', g, side)
                b = open(path, 'rb').read()
                self.send_response(200); self.send_header('Content-Type', 'image/jpeg'); self.send_header('Content-Length', str(len(b)))
                self.send_header('Cache-Control', 'max-age=86400'); self.end_headers(); self.wfile.write(b); return
            if p.startswith('/api/tiles/'):
                layer = p.split('/')[-1]
                if layer not in ('s2_2025', 's2_2026', 's1_2025', 's1_2026'):
                    return self.send({'error': 'unknown layer'}, 404)
                return self.send({'url': sentinel_tiles(layer)})
            if p == '/api/jobs':
                return self.send(list_jobs())
            if p.startswith('/api/jobs/'):
                jid = p.split('/')[-1]
                return self.send(read_job(jid)) if os.path.exists(job_file(jid)) else self.send({'error': 'no job'}, 404)
            if p == '/api/results':
                codes = [int(x) for x in (q.get('codes', [''])[0]).split(',') if x.strip()]
                return self.send(results(codes))
            return self.static(p)
        except Exception as e:
            return self.send({'error': str(e)}, 500)

    def do_POST(self):
        p = urlparse(self.path).path.rstrip('/')
        n = int(self.headers.get('Content-Length') or 0)
        body = json.loads(self.rfile.read(n) or b'{}')
        if WEB:
            return self.send({'error': 'read-only web version: runs and labels are disabled'}, 403)
        if p == '/api/eval/label':
            EVAL.label(body['key'], body.get('label'), body.get('by', 'human'))
            return self.send({'ok': True})
        if p == '/api/run':
            codes = [int(c) for c in body.get('codes', []) if int(c) in BY_CODE]
            if not codes:
                return self.send({'error': 'no valid village codes'}, 400)
            if not (os.environ.get('GEE_PROJECT') or os.environ.get('GEE_AUTH') == 'key'):
                return self.send({'error': 'Backend has no GEE_PROJECT (or GEE_AUTH=key). Restart server with it set.'}, 400)
            key = body.get('gee_key')
            try:
                GEE_KEYS.update(json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'gee_keys.json'))))
            except Exception:
                pass
            if key and key not in GEE_KEYS:
                return self.send({'error': 'unknown gee_key'}, 400)
            j = start_job(codes, float(body.get('cutoff', 0.5)), GEE_KEYS.get(key))
            return self.send({'job': j['id']})
        return self.send({'error': 'unknown'}, 404)

    def static(self, p):
        """Serve the built frontend (frontend/dist) when present."""
        path = os.path.normpath(os.path.join(DIST, p.lstrip('/') or 'index.html'))
        if not path.startswith(os.path.normpath(DIST)) or not os.path.isfile(path):
            path = os.path.join(DIST, 'index.html')
        if not os.path.isfile(path):
            return self.send({'error': 'frontend not built; use `npm run dev` in frontend/'}, 404)
        b = open(path, 'rb').read()
        self.send_response(200)
        self.send_header('Content-Type', mimetypes.guess_type(path)[0] or 'application/octet-stream')
        self.send_header('Content-Length', str(len(b)))
        self.end_headers(); self.wfile.write(b)


if __name__ == '__main__':
    print(f'Kerala dashboard backend on http://localhost:{PORT}  (GEE_PROJECT={os.environ.get("GEE_PROJECT")}, GEE_AUTH={os.environ.get("GEE_AUTH")})')
    ThreadingHTTPServer(('0.0.0.0', PORT), H).serve_forever()
