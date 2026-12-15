import ee,json,os
KEY='/Users/karan/Desktop/sylithe/backend/gee-key.json'
# Default: company GEE account (run `earthengine authenticate` once, then set GEE_PROJECT=<company cloud project id>).
# Fallback: set GEE_AUTH=key to use the Sylithe service key (project chm-chhelu).
def init():
    if os.environ.get('GEE_AUTH')=='key':
        d=json.load(open(KEY)); ee.Initialize(ee.ServiceAccountCredentials(d['client_email'],KEY),project=d['project_id'])
    else:
        ee.Initialize(project=os.environ.get('GEE_PROJECT','gmp-demo-project-393576348'))
T1=('2024-12-01','2025-04-01'); T2=('2025-12-01','2026-04-01'); REC=('2026-07-01','2026-12-01')
def s2(geom,t):
    cs=ee.ImageCollection('GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED')
    c=(ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED').filterBounds(geom).filterDate(*t)
       .linkCollection(cs,['cs_cdf']).map(lambda i:i.updateMask(i.select('cs_cdf').gte(0.6))))
    return c.median()
def ndvi(img): return img.normalizedDifference(['B8','B4'])
def dw(geom,t):
    return ee.ImageCollection('GOOGLE/DYNAMICWORLD/V1').filterBounds(geom).filterDate(*t).select('built').mean()
def s1(geom,t,pol='VV'):
    c=(ee.ImageCollection('COPERNICUS/S1_GRD').filterBounds(geom).filterDate(*t)
       .filter(ee.Filter.eq('instrumentMode','IW')).filter(ee.Filter.listContains('transmitterReceiverPolarisation',pol))
       .filter(ee.Filter.eq('orbitProperties_pass','DESCENDING')).select(pol))
    return c.median()
def change_layers(geom):
    p1,p2=dw(geom,T1),dw(geom,T2)
    n1,n2=ndvi(s2(geom,T1)),ndvi(s2(geom,T2))
    v1,v2=s1(geom,T1),s1(geom,T2)
    h1,h2=s1(geom,T1,'VH'),s1(geom,T2,'VH')
    dP=p2.subtract(p1).rename('dP'); dN=n2.subtract(n1).rename('dN'); dV=v2.subtract(v1).rename('dVV'); dH=h2.subtract(h1).rename('dVH')
    dwnew=p1.lt(0.3).And(p2.gt(0.5))
    confirm=dwnew.And(dV.gt(2).Or(dN.lt(-0.15)))
    return dict(p1=p1,p2=p2,n1=n1,n2=n2,v1=v1,v2=v2,dP=dP,dN=dN,dV=dV,dH=dH,dwnew=dwnew.rename('dwnew'),confirm=confirm.rename('confirm'))
