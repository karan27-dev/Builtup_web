"""Shared setup for the district run (final team methodology, 2 Dec 2026)."""
import ee, json, os, re, csv
PROJECT = os.environ.get('GEE_PROJECT', 'gmp-demo-project-393576348')
ASSETS = f'projects/{PROJECT}/assets'
ROOT = '/Users/karan/Desktop/Kerala'
def init():
    ee.Initialize(project=PROJECT)

def parse_multipolygon(wkt):
    body = wkt[wkt.index('('):].strip()
    body = re.sub(r'(-?\d+\.?\d*)\s+(-?\d+\.?\d*)', r'[\1,\2]', body).replace('(', '[').replace(')', ']')
    polys = json.loads(body)
    return [[[[round(x, 5), round(y, 5)] for x, y in ring] for ring in poly] for poly in polys]

def wait_asset(path, timeout=1800):
    import time
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            ee.data.getAsset(path); return True
        except Exception:
            time.sleep(15)
    raise TimeoutError(path)
