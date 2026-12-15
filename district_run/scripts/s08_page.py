"""Assemble the presentation page folder (index.html + data.json + boundaries.json + images) for one district."""
import sys, os, csv, json, shutil, datetime
from PIL import Image
ROOT = '/Users/karan/Desktop/Kerala'
DIST = sys.argv[1] if len(sys.argv) > 1 else 'Ernakulam'
dl = DIST.lower(); OUT = f'{ROOT}/district_run/{dl}'; PG = f'{OUT}/page'
if os.path.exists(PG): shutil.rmtree(PG)
os.makedirs(f'{PG}/img/sites', exist_ok=True)
ov = json.load(open(f'{OUT}/overview_meta.json'))
sites = list(csv.DictReader(open(f'{OUT}/sites_all.csv')))
imgs = {r['site_id']: r for r in json.load(open(f'{OUT}/site_images.json'))}
series = json.load(open(f'{OUT}/series_AB.json'))
vill = list(csv.DictReader(open(f'{OUT}/village_ranking.csv')))
heat = list(csv.DictReader(open(f'{ROOT}/district_run/good_months_by_district.csv')))
cm = json.load(open(f'{ROOT}/district_run/common_good_months.json'))
from dr_lib_months import ML  # noqa
MN = ['', 'Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']

# base layers → web-size JPEGs
w0, h0 = Image.open(f'{OUT}/images/overview_s2_2026.jpg').size
layers = []
for f, name, cap in [('overview_s2_2026', 'Sentinel-2 2026', 's2_2026'), ('overview_s2_2025', 'Sentinel-2 2025', 's2_2025'),
                     ('overview_dw_2026', 'DW built 2026', 'dw_2026'), ('overview_dw_2025', 'DW built 2025', 'dw_2025'),
                     ('overview_dvv', 'Radar ΔVV', 'dvv')]:
    shutil.copy(f'{OUT}/images/{f}.jpg', f'{PG}/img/{f}.jpg')
    s = ov['seasons']
    mlist = ', '.join(MN[m] for m in ov['months'])
    c = {'s2_2026': f"Sentinel-2 median, season 2026 ({mlist}): {s['2026']['n']} scenes {s['2026']['first']} → {s['2026']['last']}",
         's2_2025': f"Sentinel-2 median, season 2025 ({mlist}): {s['2025']['n']} scenes {s['2025']['first']} → {s['2025']['last']}",
         'dw_2026': 'Dynamic World built-up probability, season 2026 mean (0 dark → 0.8 bright)',
         'dw_2025': 'Dynamic World built-up probability, season 2025 mean (0 dark → 0.8 bright)',
         'dvv': 'Sentinel-1 VV change, season 2026 − 2025 (blue −6 dB · red +6 dB), descending orbit'}[cap]
    layers.append(dict(name=name, file=f'img/{f}.jpg', cap=c))

def b(x): return None if x in ('', 'None', None) else x == 'True'
def fl(x):
    try: return float(x)
    except Exception: return None
out_sites, pts_c = [], []
VIS = json.load(open(f'{OUT}/visual_check_claude.json'))
num = {'A': 0, 'B': 0}
for r in sites:
    if r['tier'] == 'C': pts_c.append([round(float(r['lon']), 5), round(float(r['lat']), 5)]); continue
    if r['tier'] not in ('A', 'B'): continue
    im = imgs.get(r['site_id'], {})
    wb = {}
    if im.get('wb_before') and im.get('wb_after'):
        for t in ('before', 'after'):
            src = f"{OUT}/images/{im['wb_' + t]['file']}"
            if os.path.exists(src): shutil.copy(src, f"{PG}/img/{im['wb_' + t]['file']}")
            wb[t] = dict(file=f"img/{im['wb_' + t]['file']}", date=im['wb_' + t]['date'])
        wb['covers'] = im.get('wb_after_covers_change'); wb['note'] = im.get('wb_note')
    s2 = {}
    for t in ('before', 'after'):
        x = im.get('s2_' + t)
        if x:
            shutil.copy(f"{OUT}/images/{x['file']}", f"{PG}/img/{x['file']}"); s2[t] = dict(file=f"img/{x['file']}", date=x['date'])
    ser = series.get(r['site_id'], {})
    num[r['tier']] += 1
    out_sites.append(dict(id=r['site_id'], code=f"{r['tier']}-{num[r['tier']]:02d}", vis=VIS.get(r['site_id']), tier=r['tier'], status=r['status'], village=r['village'], taluk=r['taluk'], terrain=r['terrain'],
        lon=float(r['lon']), lat=float(r['lat']), area=fl(r['area_m2']), len=fl(r['length_m']), wid=fl(r['width_m']),
        jump=r['jump_month'] or None, step=fl(r['radar_step_db']), score=fl(r['score']), agree=r['agreeing'].split(),
        z={k: fl(r[f'z_{k}']) for k in ('p', 'vv', 'ratio', 'ndvi', 'bsi', 'ndbi')},
        rc=b(r['radar_check']), nc=b(r['ndvi_check']), dc=b(r['dw_check']), wb=wb, s2=s2))
SER = {}
for s in out_sites:
    ser = series.get(s['id'], {})
    SER[s['id']] = {k: [None if ser.get(f'{k}_{m}') is None else round(ser[f'{k}_{m}'], 3) for m in ML] for k in ('vv', 'p', 'n')}
tiers = {t: sum(r['tier'] == t for r in sites) for t in 'ABC'}
rej = sum(r['tier'] == '-' for r in sites)
ha = sum(float(r['area_m2']) for r in sites if r['tier'] in 'AB' and r['tier']) / 1e4
vab = len({r['village_code'] for r in sites if r['tier'] in ('A', 'B') and r['village'] != '(town)'})
named_v = [v for v in vill]
topv = sorted(named_v, key=lambda v: -float(v['new_ha_AB']))[:3]
covers = sum(1 for s in out_sites if s['wb'].get('covers'))
data = dict(district=DIST, bbox=ov['bbox'], img=dict(w=w0, h=h0), layers=layers, sites=out_sites, c=pts_c, series=SER, months=ML,
    sig=['p', 'vv', 'ratio', 'ndvi', 'bsi', 'ndbi'],
    signame=dict(p='DW built', vv='Radar VV', ratio='VV−VH', ndvi='NDVI fall', bsi='Bare soil', ndbi='NDBI'),
    kpis=dict(A=tiers['A'], B=tiers['B'], C=tiers['C'], rejected=rej, ha_AB=ha, villages_AB=vab),
    lede=(f"{tiers['A']} high-confidence (Tier A) and {tiers['B']} medium-confidence (Tier B) new construction sites, {ha:.1f} ha in total, "
          f"{sum(1 for x in out_sites if x['village']=='(town)')} of them in towns and the rest across {vab} of {len(named_v)} villages, out of 13,900 raw candidates that persistence cut down. Most new hectares among villages: " + ', '.join(f"{v['village']} ({float(v['new_ha_AB']):.1f} ha)" for v in topv) +
          f". {covers} of {len(out_sites)} A/B sites have a high-resolution image dated after the change; the rest need a newer image or a field visit."),
    meta=f"Season 2025 vs season 2026, months {', '.join(MN[m] for m in ov['months'])} · baseline seasons 2021–2024 · generated {datetime.date.today():%d %b %Y} · method: Kerala New Built-up Detection, Final Methodology (No Model), 2 Dec 2026",
    villages=[{k: (fl(v[k]) if k not in ('village', 'taluk', 'terrain', 'village_code') else v[k]) for k in v} for v in vill],
    heat=heat, common=cm['common_good_months_all_year'],
    monthsub=f"Number of baseline years (of 4, 2021–2024) in which each month had < 50 mm CHIRPS rain and ≥ 60% cloud-free Sentinel-2 pixels. Bold columns pass in all 14 districts. Season months used: {', '.join(MN[m] for m in cm['season_months'])}.",
    mods=json.load(open(f'{OUT}/modifications.json')), steps=json.load(open(f'{OUT}/steps_status.json')),
    foot=json.load(open(f'{OUT}/footer.json')))
json.dump(data, open(f'{PG}/data.json', 'w'), separators=(',', ':'))
# village outlines → SVG paths in image pixel space
W, S_, E, N = ov['bbox']
X = lambda lon: (lon - W) / (E - W) * w0; Y = lambda lat: (N - lat) / (N - S_) * h0
bd = []
for f in json.load(open(f'{ROOT}/kerala_villages.geojson'))['features']:
    p = f['properties']
    if p['DISTRICT_NAME'] != DIST: continue
    g = f['geometry']; polys = g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]
    d = ''
    for poly in polys:
        ring = poly[0][::2] if len(poly[0]) > 400 else poly[0]
        d += 'M' + 'L'.join(f'{X(x):.1f},{Y(y):.1f}' for x, y in ring) + 'Z'
    bd.append(dict(name=p['VILLAGE_NAME'] or f"Town {p['VILLAGE_CODE']}", named=bool(p['VILLAGE_NAME']), d=d))
json.dump(bd, open(f'{PG}/boundaries.json', 'w'), separators=(',', ':'))
shutil.copy(f'{ROOT}/district_run/scripts/page_template.html', f'{PG}/index.html')
print('page', PG, len(out_sites), 'A/B sites', len(pts_c), 'C')
