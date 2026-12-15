#!/bin/bash
set -e
export GEE_PROJECT=gmp-demo-project-393576348 VILLAGES=627557,628149,627348,627561,627162 OUT_DIR=/Users/karan/Desktop/Kerala/district_run/five_v DW_MIN_PX=3
PY=/opt/homebrew/opt/python@3.14/bin/python3.14
cd /Users/karan/Desktop/Kerala/combined_pipeline/pipeline
$PY -W ignore p1_dw_rule.py > $OUT_DIR/p1.log 2>&1
$PY -W ignore p2_infill_rule.py > $OUT_DIR/p2.log 2>&1
$PY -W ignore p3_features.py dw > $OUT_DIR/p3.log 2>&1
$PY -W ignore /Users/karan/Desktop/Kerala/district_run/scripts/s91_newvillage_pixels.py > $OUT_DIR/px.log 2>&1
echo DONE
