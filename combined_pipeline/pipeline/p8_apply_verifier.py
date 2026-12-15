"""p8: score every candidate (Branch A + B + C, all classes) with the trained verifier -> NEW_BUILTUP / CLR.

needs OUT_DIR/verifier_features.csv (p7).  Writes OUT_DIR/two_class_patches.geojson:
  p_new  = verifier probability the patch is real new construction (NEW or CLR)
  p_clr  = probability it is a clear / under-construction site, given it is real
  class2 = CLR if p_clr >= 0.5 else NEW_BUILTUP   (all candidates kept; the map / grid filter on p_new >= 0.48)
"""
import csv, json, os, pickle, sys
import numpy as np
sys.path.insert(0, '/Users/karan/Desktop/Kerala/combined_pipeline/verifier')
from train_verifier import featurize

OUT = os.environ['OUT_DIR']
M = pickle.load(open(os.environ.get('VERIFIER_MODEL', '/Users/karan/Desktop/Kerala/combined_pipeline/verifier/model.pkl'), 'rb'))
F = {r['id']: r for r in csv.DictReader(open(os.path.join(OUT, 'verifier_features.csv')))}
feats = []
for fn in ('combined_patches.geojson', 'bare_patches.geojson'):
    p = os.path.join(OUT, fn)
    if os.path.exists(p):
        feats += [f for f in json.load(open(p))['features'] if f['properties']['id'] in F]
if feats:
    X = np.array([[featurize(F[f['properties']['id']])[n] for n in M['names']] for f in feats], float)
    pn = M['model'].predict_proba(X)[:, 1]; pc = M['model_clr'].predict_proba(X)[:, 1]
    for f, a, b in zip(feats, pn, pc):
        q = f['properties']; q['src_class'] = q.get('final_class'); q['p_new'] = round(float(a), 4); q['p_clr'] = round(float(b), 4)
        q['class2'] = 'CLR' if b >= 0.5 else 'NEW_BUILTUP'
json.dump({'type': 'FeatureCollection', 'features': feats}, open(os.path.join(OUT, 'two_class_patches.geojson'), 'w'))
print('scored', len(feats), 'kept>=0.48', sum(f['properties']['p_new'] >= M['thr'] for f in feats))
