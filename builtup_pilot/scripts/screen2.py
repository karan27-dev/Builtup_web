import ee,json,sys,csv
from common import *
init()
F=[f for f in json.load(open('/Users/karan/Desktop/Kerala/kerala_villages.geojson'))['features'] if f['properties']['VILLAGE_NAME'].strip()]
def rnd(c): return [rnd(x) for x in c] if isinstance(c[0],list) else [round(c[0],5),round(c[1],5)]
feats=[ee.Feature(ee.Geometry.MultiPolygon(rnd(f['geometry']['coordinates'])),{'code':f['properties']['VILLAGE_CODE']}) for f in F]
kerala=ee.Geometry.Rectangle([74.8,8.2,77.5,12.9])
L=change_layers(kerala)
img=ee.Image.cat([L['dP'].gt(0.2).rename('dP20'),L['dV'].gt(3).And(L['p2'].gt(0.25)).rename('sar3'),L['dP'].gt(0.15).And(L['dV'].gt(2).Or(L['dN'].lt(-0.15))).rename('combo'),L['p1'].gt(0.35).rename('built35')]).unmask(0).multiply(ee.Image.pixelArea()).divide(1e4)
out=open('screen2.csv','w',newline=''); w=None
B=50
for i in range(0,len(feats),B):
    fc=ee.FeatureCollection(feats[i:i+B])
    for tries in range(3):
        try:
            r=img.reduceRegions(fc,ee.Reducer.sum(),scale=20,tileScale=4).getInfo(); break
        except Exception as e: print('retry',i,str(e)[:120],file=sys.stderr)
    for f in r['features']:
        p=f['properties']
        if w is None: w=csv.DictWriter(out,fieldnames=list(p)); w.writeheader()
        w.writerow(p)
    out.flush(); print(i+B,file=sys.stderr)
