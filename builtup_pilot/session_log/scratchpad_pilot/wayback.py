import json,sys,re,math,requests,io
from concurrent.futures import ThreadPoolExecutor
from PIL import Image,ImageDraw
code=sys.argv[1]; od=f'out/{code}'; meta=json.load(open(f'{od}/meta.json'))
cfg=json.load(open('wbconfig.json'))
rel=sorted([(re.search(r'\d{4}-\d{2}-\d{2}',v['itemTitle']).group(),int(k),v) for k,v in cfg.items() if re.search(r'\d{4}-\d{2}-\d{2}',v['itemTitle'])])
rel=[r for r in rel if r[0]>='2023-06-01']
TM='https://wayback.maptiles.arcgis.com/arcgis/rest/services/World_Imagery/MapServer/tilemap'
S=requests.Session()
def txy(lon,lat,z):
    n=2**z; return ((lon+180)/360*n, (1-math.asinh(math.tan(math.radians(lat)))/math.pi)/2*n)
def actual(r,z,x,y):
    try:
        t=S.get(f'{TM}/{r[1]}/{z}/{y}/{x}',timeout=20).json()
        return (t.get('select') or [r[1]])[0] if t.get('data',[0])[0] else None
    except Exception: return None
def capture(num,lon,lat):
    v=[r for r in rel if r[1]==num]
    if not v: return None
    base=v[0][2]['metadataLayerUrl'].rstrip('/')
    import datetime
    for lyr in (4,5,6,3):
        try:
            q=S.get(f"{base}/{lyr}/query",params=dict(geometry=f'{lon},{lat}',geometryType='esriGeometryPoint',inSR=4326,spatialRel='esriSpatialRelIntersects',outFields='SRC_DATE2,SRC_RES,NICE_DESC',returnGeometry='false',f='json'),timeout=25).json()
            if not q.get('features'): continue
            a=q['features'][0]['attributes']; d=a.get('SRC_DATE2')
            d=datetime.datetime.fromtimestamp(d/1000,datetime.UTC).strftime('%Y-%m-%d') if isinstance(d,(int,float)) else d
            return dict(date=d,res=a.get('SRC_RES'),src=a.get('NICE_DESC'))
        except Exception: pass
    return None
def chip(num,lon,lat,z=18,size=640,fn=None):
    fx,fy=txy(lon,lat,z); r=[v for v in rel if v[1]==num][0]
    url=r[2]['itemURL']
    x0,y0=int(fx)-2,int(fy)-2; im=Image.new('RGB',(256*5,256*5))
    def get(ij):
        i,j=ij
        b=S.get(url.replace('{level}',str(z)).replace('{row}',str(y0+j)).replace('{col}',str(x0+i)),timeout=30).content
        try: im.paste(Image.open(io.BytesIO(b)).convert('RGB'),(256*i,256*j))
        except Exception: pass
    with ThreadPoolExecutor(8) as ex: list(ex.map(get,[(i,j) for i in range(5) for j in range(5)]))
    cx,cy=(fx-x0)*256,(fy-y0)*256
    im=im.crop((int(cx-size/2),int(cy-size/2),int(cx+size/2),int(cy+size/2)))
    d=ImageDraw.Draw(im); R=70
    d.ellipse((size/2-R,size/2-R,size/2+R,size/2+R),outline=(255,45,85),width=4)
    im.save(fn,quality=82)
out=[]
for k,h in enumerate(meta['hotspots'][:5]):
    fx,fy=txy(h['lon'],h['lat'],17); x,y=int(fx),int(fy)
    with ThreadPoolExecutor(16) as ex: acts=list(ex.map(lambda r:actual(r,17,x,y),rel))
    nums=sorted({a for a in acts if a},key=lambda n:[r[0] for r in rel if r[1]==n][0] if any(r[1]==n for r in rel) else '0')
    nums=[n for n in nums if any(r[1]==n for r in rel)]
    caps=[(n,capture(n,h['lon'],h['lat'])) for n in nums]
    print(k,[(n,c and c['date']) for n,c in caps],file=sys.stderr)
    if len(caps)<2: out.append(dict(i=k,images=[])); continue
    # before: latest capture dated before 2025-04; else earliest. after: newest
    before=[c for c in caps if c[1] and c[1]['date'] and c[1]['date']<'2025-04-01']
    b=before[-1] if before else caps[0]; a=caps[-1]
    if b[0]==a[0]: out.append(dict(i=k,images=[])); continue
    imgs=[]
    for tag,(n,c) in [('before',b),('after',a)]:
        fn=f'{od}/wb_{k}_{tag}.jpg'; chip(n,h['lon'],h['lat'],fn=fn); imgs.append(dict(tag=tag,file=fn.split('/')[-1],release=n,capture=c))
    out.append(dict(i=k,images=imgs,all=[(n,c) for n,c in caps]))
json.dump(out,open(f'{od}/wayback.json','w'),indent=1)
print('done',[(o['i'],[(i['tag'],i['capture'] and i['capture']['date']) for i in o['images']]) for o in out])
