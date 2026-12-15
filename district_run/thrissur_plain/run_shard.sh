#!/bin/bash
# usage: run_shard.sh <i>  -> p1 DW rule + p3 features for shard i
i=$1; D=/Users/karan/Desktop/Kerala/district_run/thrissur_plain
export GEE_PROJECT=gmp-demo-project-393576348 VILLAGES=$(cat $D/shard$i.txt) OUT_DIR=$D/shard$i
mkdir -p $OUT_DIR; cd /Users/karan/Desktop/Kerala/combined_pipeline/pipeline
PY=/opt/homebrew/opt/python@3.14/bin/python3.14
$PY -W ignore p1_dw_rule.py > $OUT_DIR/p1.log 2>&1 && $PY -W ignore p3_features.py dw > $OUT_DIR/p3.log 2>&1 && echo done > $OUT_DIR/DONE
