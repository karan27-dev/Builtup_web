import ee,json,sys,os,requests,math
from common import *
init()
code=sys.argv[1]; od=f'out/{code}'; os.makedirs(od,exist_ok=True)
F=[f for f in json.load(open('/Users/karan/Desktop/Kerala/kerala_villages.geojson'))['features'] if f['properties']['VILLAGE_CODE']==code][0]
g=ee.Geometry.MultiPolygon(F['geometry']['coordinates'])
fc=ee.FeatureCollection([ee.Feature(g)])
xs=[];ys=[]
def walk(c):
    if isinstance(c[0],(int,float)): xs.append(c[0]); ys.append(c[1])
    else: [walk(x) for x in c]
walk(F['geometry']['coordinates'])
pad=0.004; W,S,E,N=min(xs)-pad,min(ys)-pad,max(xs)+pad,max(ys)+pad
region=ee.Geometry.Rectangle([W,S,E,N],None,False)
L=change_layers(region)
# recent activity: S1 VV rise after Mar 2026 on land that was not built in early 2026
vr=s1(region,REC); recent=vr.subtract(L['v2']).gt(3).And(L['p2'].lt(0.35)).rename('recent')
inside=ee.Image(0).paint(fc,1).eq(1)
conf=L['dP'].gt(0.15).And(L['dV'].gt(2).Or(L['dN'].lt(-0.15))).And(inside).selfMask()
conf=conf.updateMask(conf.connectedPixelCount(50,True).gte(4))
rec=recent.And(inside).selfMask(); rec=rec.updateMask(rec.connectedPixelCount(50,True).gte(4))
outline=ee.Image().byte().paint(fc,1,3).visualize(palette=['ffffff'])
px=1400; dims={'dimensions':px,'region':region,'format':'png'}
def thumb(img,name):
    url=img.getThumbURL(dims); open(f'{od}/{name}.png','wb').write(requests.get(url,timeout=300).content)
rgb=lambda t:s2(region,t).visualize(bands=['B4','B3','B2'],min=150,max=2200,gamma=1.25)
thumb(ee.ImageCollection([rgb(T1),outline]).mosaic(),'s2_2025')
thumb(ee.ImageCollection([rgb(T2),outline]).mosaic(),'s2_2026')
pal=['0b0f14','3b2a4a','8a3b5c','d9604a','f7b23b','fff2a8']
thumb(ee.ImageCollection([L['p1'].visualize(min=0,max=0.8,palette=pal),outline]).mosaic(),'dw_2025')
thumb(ee.ImageCollection([L['p2'].visualize(min=0,max=0.8,palette=pal),outline]).mosaic(),'dw_2026')
thumb(ee.ImageCollection([L['dV'].visualize(min=-6,max=6,palette=['2166ac','f7f7f7','b2182b']),outline]).mosaic(),'s1_dvv')
# transparent overlays
for img,name,col in [(conf,'ov_confirm','ff2d55'),(rec,'ov_recent','00e5ff')]:
    url=img.visualize(palette=[col]).getThumbURL(dims); open(f'{od}/{name}.png','wb').write(requests.get(url,timeout=300).content)
# hotspots
vec=conf.reduceToVectors(geometry=g,scale=10,geometryType='polygon',eightConnected=True,maxPixels=1e9,bestEffort=True)
vec=vec.map(lambda f:f.set('ha',f.geometry().area(1).divide(1e4)))
top=vec.sort('ha',False).limit(8)
stk=ee.Image.cat([L['p1'].rename('p1'),L['p2'].rename('p2'),L['dV'],L['dN']])
top=stk.reduceRegions(top,ee.Reducer.mean(),10)
hs=[]
for f in top.getInfo()['features']:
    c=ee.Geometry(f['geometry']).centroid(1).coordinates().getInfo()
    p=f['properties']; hs.append(dict(lon=c[0],lat=c[1],ha=p['ha'],p1=p.get('p1'),p2=p.get('p2'),dVV=p.get('dVV'),dN=p.get('dN')))
# village stats
area=ee.Image.pixelArea().divide(1e4)
dem=ee.ImageCollection('COPERNICUS/DEM/GLO30_2024_1').select('DEM').mosaic().setDefaultProjection('EPSG:4326',None,30)
slope=ee.Terrain.slope(dem)
st=ee.Image.cat([area.updateMask(L['p1'].gt(0.35)).rename('built25'),area.updateMask(L['p2'].gt(0.35)).rename('built26'),
  area.updateMask(conf.mask()).rename('new_conf'),area.updateMask(rec.mask()).rename('recent'),area.updateMask(L['dN'].lt(-0.15)).rename('veg_loss'),
  area.rename('area')]).reduceRegion(ee.Reducer.sum(),g,10,maxPixels=1e10,tileScale=4).getInfo()
topo=ee.Image.cat([dem.rename('elev'),slope.rename('slope')]).reduceRegion(ee.Reducer.median(),g,30,maxPixels=1e9).getInfo()
# monthly time series at hotspots (DW built prob + S1 VV)
months=[(y,m) for y in (2024,2025,2026) for m in range(1,13) if (y,m)<=(2026,11)]
ts=[]
for h in hs[:4]:
    pt=ee.Geometry.Point([h['lon'],h['lat']]).buffer(25)
    def mon(ym):
        s=ee.Date.fromYMD(ym[0],ym[1],1); e=s.advance(1,'month')
        d=ee.ImageCollection('GOOGLE/DYNAMICWORLD/V1').filterBounds(pt).filterDate(s,e).select('built').mean()
        v=ee.ImageCollection('COPERNICUS/S1_GRD').filterBounds(pt).filterDate(s,e).filter(ee.Filter.eq('instrumentMode','IW')).filter(ee.Filter.eq('orbitProperties_pass','DESCENDING')).select('VV').mean()
        r=ee.Image.cat([d.rename('b'),v.rename('vv')]).reduceRegion(ee.Reducer.mean(),pt,10)
        return ee.Feature(None,r)
    res=ee.FeatureCollection([mon(ym) for ym in months]).getInfo()['features']
    ts.append([{'t':f'{y}-{m:02d}','b':r['properties'].get('b'),'vv':r['properties'].get('vv')} for (y,m),r in zip(months,res)])
json.dump(dict(code=code,props=F['properties'],bbox=[W,S,E,N],px=px,hotspots=hs,stats=st,topo=topo,ts=ts),open(f'{od}/meta.json','w'),indent=1)
print(code,F['properties']['VILLAGE_NAME'],st,topo,len(hs))
