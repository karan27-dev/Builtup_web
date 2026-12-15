"""Best before/after imagery per patch, for visual evaluation.

before = newest Esri Wayback capture dated <= BEFORE_MAX (default 2025-03-31), searched over ALL Wayback releases
after  = newest Wayback capture dated >= AFTER_MIN (default 2026-01-01), from the latest releases
fallback (no Wayback capture in the window) = Sentinel-2 Jan-Mar median chip from Earth Engine (10 m)
Chips are JPEGs with the patch outlined, cached in runs/eval/chips/.
"""
import io, os, re, json, math, datetime, threading
import requests
from PIL import Image, ImageDraw

S = requests.Session(); S.headers['User-Agent'] = 'geo-research-client/1.0'
S.mount('https://', requests.adapters.HTTPAdapter(pool_connections=32, pool_maxsize=64))
BEFORE_MAX = os.environ.get('EVAL_BEFORE_MAX', '2025-03-31')
AFTER_MIN = os.environ.get('EVAL_AFTER_MIN', '2026-01-01')
_REL = None
_LOCK = threading.Lock()


def releases():
    """[(release_date, id, cfg)] oldest first."""
    global _REL
    if _REL is None:
        cfg = S.get('https://s3-us-west-2.amazonaws.com/config.maptiles.arcgis.com/waybackconfig.json', timeout=60).json()
        _REL = sorted((re.search(r'\d{4}-\d{2}-\d{2}', v['itemTitle']).group(), int(k), v)
                      for k, v in cfg.items() if re.search(r'\d{4}-\d{2}-\d{2}', v['itemTitle']))
    return _REL


def capture(rel, lon, lat):
    base = rel[2]['metadataLayerUrl'].rstrip('/')
    for lyr in (4, 5, 6, 3):    # 30 cm, 60 cm, 1.2 m, ...
        try:
            q = S.get(f'{base}/{lyr}/query', params=dict(geometry=f'{lon},{lat}', geometryType='esriGeometryPoint', inSR=4326,
                      spatialRel='esriSpatialRelIntersects', outFields='SRC_DATE2,SRC_RES', returnGeometry='false', f='json'), timeout=30).json()
            if q.get('features'):
                a = q['features'][0]['attributes']
                return datetime.datetime.fromtimestamp(a['SRC_DATE2'] / 1000, datetime.UTC).strftime('%Y-%m-%d'), a.get('SRC_RES')
        except Exception:
            pass
    return None, None


_PCACHE = {}


def pick(lon, lat):
    """Return dict(before=..., after=...) each {id, release, capture, res} or None.
    Capture date is NOT monotonic in release date (Esri sometimes swaps back to an older, sharper image), so scan every
    release since 2024-06 at this point: before = newest capture <= BEFORE_MAX, after = newest capture >= AFTER_MIN.
    Cached on a ~100 m grid."""
    from concurrent.futures import ThreadPoolExecutor
    key = (round(lon, 3), round(lat, 3))
    if key in _PCACHE:
        return _PCACHE[key]
    R = [r for r in releases() if r[0] >= '2024-06-01']
    with ThreadPoolExecutor(8) as ex:
        caps = list(ex.map(lambda r: (r, *capture(r, lon, lat)), R))

    def best(ok):
        c = [(d, rel[0], rel, res) for rel, d, res in caps if d and ok(d)]
        if not c:
            return None
        d, _, rel, res = max(c, key=lambda x: (x[0], x[1]))   # newest capture, then newest release holding it
        return dict(id=rel[1], release=rel[0], capture=d, res=res)
    out = dict(before=best(lambda d: d <= BEFORE_MAX), after=best(lambda d: d >= AFTER_MIN))
    _PCACHE[key] = out
    return out


# ---------------- chips ----------------
def txy(lon, lat, z):
    n = 2 ** z
    return (lon + 180) / 360 * n * 256, (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n * 256


def rings(geom):
    ps = geom['coordinates'] if geom['type'] == 'MultiPolygon' else [geom['coordinates']]
    return [p[0] for p in ps]


def bbox(geom):
    pts = [q for r in rings(geom) for q in r]
    return min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)


def zoom_for(geom):
    x0, y0, x1, y1 = bbox(geom)
    span = max((x1 - x0) * 109000, (y1 - y0) * 110600)      # metres
    return 19 if span < 40 else 18 if span < 90 else 17 if span < 200 else 16


SIZE = 420


def outline(im, geom, fx, color=(255, 230, 0)):
    d = ImageDraw.Draw(im)
    for r in rings(geom):
        pts = [(fx(p[0], p[1])) for p in r]
        d.line(pts + [pts[0]], fill=color, width=2)
    return im


def wayback_chip(rel_id, geom):
    rel = next(r for r in releases() if r[1] == rel_id)
    x0b, y0b, x1b, y1b = bbox(geom); lon, lat = (x0b + x1b) / 2, (y0b + y1b) / 2
    z = zoom_for(geom); cx, cy = txy(lon, lat, z); x0, y0 = int(cx - SIZE / 2), int(cy - SIZE / 2)
    tx0, ty0, tx1, ty1 = x0 // 256, y0 // 256, (x0 + SIZE) // 256, (y0 + SIZE) // 256
    im = Image.new('RGB', ((tx1 - tx0 + 1) * 256, (ty1 - ty0 + 1) * 256), (30, 30, 30)); url = rel[2]['itemURL']
    import time
    for i in range(tx0, tx1 + 1):
        for j in range(ty0, ty1 + 1):
            for attempt in range(5):     # Esri throttles bursts: retry with back-off; never save a chip with a hole
                try:
                    r = S.get(url.replace('{level}', str(z)).replace('{row}', str(j)).replace('{col}', str(i)), timeout=40)
                    r.raise_for_status()
                    im.paste(Image.open(io.BytesIO(r.content)).convert('RGB'), ((i - tx0) * 256, (j - ty0) * 256))
                    break
                except Exception:
                    if attempt == 4:
                        raise RuntimeError(f'wayback tile {z}/{j}/{i} failed')
                    time.sleep(1.5 * (attempt + 1))
    im = im.crop((x0 - tx0 * 256, y0 - ty0 * 256, x0 - tx0 * 256 + SIZE, y0 - ty0 * 256 + SIZE))
    return outline(im, geom, lambda a, b: (txy(a, b, z)[0] - x0, txy(a, b, z)[1] - y0)), z


def s2_chip(year, geom, z):
    """Sentinel-2 Jan-Mar median for the same window as the Wayback chip (EPSG:3857)."""
    import ee
    x0b, y0b, x1b, y1b = bbox(geom); lon, lat = (x0b + x1b) / 2, (y0b + y1b) / 2
    cx, cy = txy(lon, lat, z); h = SIZE / 2; n = 2 ** z * 256

    def ll(px, py):
        return px / n * 360 - 180, math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * py / n))))
    w, s = ll(cx - h, cy + h); e, nn = ll(cx + h, cy - h)
    csp = ee.ImageCollection('GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED')
    region = ee.Geometry.Rectangle([w, s, e, nn])
    img = (ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED').filterBounds(region).filterDate(f'{year}-01-01', f'{year}-04-01')
           .linkCollection(csp, ['cs_cdf']).map(lambda i: i.updateMask(i.select('cs_cdf').gte(0.6))).median())
    url = img.visualize(bands=['B4', 'B3', 'B2'], min=0, max=2600, gamma=1.15).getThumbURL(
        dict(region=region, dimensions=f'{SIZE}x{SIZE}', crs='EPSG:3857', format='jpg'))
    im = Image.open(io.BytesIO(S.get(url, timeout=60).content)).convert('RGB').resize((SIZE, SIZE), Image.NEAREST)
    x0, y0 = cx - h, cy - h
    return outline(im, geom, lambda a, b: (txy(a, b, z)[0] - x0, txy(a, b, z)[1] - y0))


class Store:
    """Pairs + chips cache and labels, under runs/eval/."""

    def __init__(self, root):
        self.root = os.path.join(root, 'eval'); os.makedirs(os.path.join(self.root, 'chips'), exist_ok=True)
        self.pairs_path = os.path.join(self.root, 'pairs.json'); self.labels_path = os.path.join(self.root, 'labels.json')
        self.pairs = self._load(self.pairs_path); self.labels = self._load(self.labels_path)

    def _load(self, p):
        try:
            return json.load(open(p))
        except Exception:
            return {}

    def pair(self, pid, geom):
        if pid in self.pairs:
            return self.pairs[pid]
        x0, y0, x1, y1 = bbox(geom)
        pr = pick((x0 + x1) / 2, (y0 + y1) / 2)
        with _LOCK:
            self.pairs[pid] = pr
            json.dump(self.pairs, open(self.pairs_path, 'w'))
        return pr

    def chip(self, pid, geom, side):
        """side: before | after -> (jpeg path, meta)."""
        pr = self.pair(pid, geom)
        path = os.path.join(self.root, 'chips', f'{pid}_{side}.jpg')
        meta = pr.get(side)
        if not os.path.exists(path):
            z = zoom_for(geom)
            if meta:
                im, z = wayback_chip(meta['id'], geom)
            else:
                im = s2_chip(2025 if side == 'before' else 2026, geom, z)
            im.save(path, quality=88)
        return path, meta

    def label(self, key, value, who='human'):
        with _LOCK:
            if value:
                self.labels[key] = dict(label=value, by=who, t=datetime.datetime.now().isoformat(timespec='seconds'))
            else:
                self.labels.pop(key, None)
            json.dump(self.labels, open(self.labels_path, 'w'), indent=0)
