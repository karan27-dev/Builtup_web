#!/bin/bash
# after run.sh: Branch A v4 bright-core score (core 20%, cut 0.70)
set -e
export GEE_PROJECT=gmp-demo-project-393576348 OUT_DIR=/Users/karan/Desktop/Kerala/district_run/plain_10r THREADS=2
PY=/opt/homebrew/opt/python@3.14/bin/python3.14; H=/Users/karan/Desktop/Kerala/combined_pipeline
cd $H/pipeline
$PY -W ignore $H/tools/bright_core.py sample > $OUT_DIR/core.log 2>&1
$PY -W ignore $H/tools/bright_core.py score >> $OUT_DIR/core.log 2>&1
tail -1 $OUT_DIR/core.log
