#!/bin/bash
# 2 more random plain villages, approach v4 (A core score + B score)
set -e
export P3_THREADS=2 GEE_PROJECT=gmp-demo-project-393576348 DW_MIN_PX=3 OUT_DIR=/Users/karan/Desktop/Kerala/district_run/plain_5i
export VILLAGES=628139,628145,628206,628148,627898
PY=/opt/homebrew/opt/python@3.14/bin/python3.14
H=/Users/karan/Desktop/Kerala/combined_pipeline
cd $H/pipeline
echo "A rule";  $PY -W ignore p1_dw_rule.py > $OUT_DIR/p1.log 2>&1
echo "B rule";  $PY -W ignore p2_infill_rule.py > $OUT_DIR/p2.log 2>&1
echo "A feats"; $PY -W ignore p3_features.py dw > $OUT_DIR/p3.log 2>&1
echo "A score"; $PY -W ignore - <<'PY'
import os, json, pandas as pd, sys
sys.path.insert(0, '.'); from l1_model import prep, score, load
O = os.environ['OUT_DIR']
pa = pd.DataFrame([f['properties'] for f in json.load(open(f'{O}/dw_patches.geojson'))['features']])
x = prep(pd.read_csv(f'{O}/dw_features.csv').merge(pa[['id', 'area_m2']], on='id'))
x['score'] = score(x, load()); x[['id', 'area_m2', 'score']].round(3).to_csv(f'{O}/scores_A.csv', index=False)
print('Branch A scored', len(x))
PY
echo "B score"; $PY -W ignore $H/tools/branchB_model.py score $OUT_DIR > $OUT_DIR/pB.log 2>&1
echo "pixels";  $PY -W ignore $H/tools/pixel_values.py > $OUT_DIR/px.log 2>&1
echo "cards";   $PY -W ignore $H/tools/pixel_cards.py > $OUT_DIR/cards.log 2>&1
echo "A core"; THREADS=2 $PY -W ignore $H/tools/bright_core.py sample > $OUT_DIR/core.log 2>&1; $PY -W ignore $H/tools/bright_core.py score >> $OUT_DIR/core.log 2>&1
echo DONE
