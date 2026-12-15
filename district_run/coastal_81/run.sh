#!/bin/bash
# 2 more random plain villages, approach v4 (A core score + B score)
set -e
export P3_THREADS=8 GEE_AUTH=key GEE_PROJECT=chm-chhelu DW_MIN_PX=3 OUT_DIR=/Users/karan/Desktop/Kerala/district_run/coastal_81
export VILLAGES=628246,628251,628245,628212,628209,628254,628255,628230,628250,628226,627993,627996,627995,627196,627100,627066,627164,627162,627163,627138,628359,628436,628357,627341,627375,627540,627512,627560,627561,627526,627511,628453,628454,628509,628452,628536,627789,627908,627871,627788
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
echo "A core"; THREADS=8 $PY -W ignore $H/tools/bright_core.py sample > $OUT_DIR/core.log 2>&1; $PY -W ignore $H/tools/bright_core.py score >> $OUT_DIR/core.log 2>&1
echo DONE
