#!/bin/zsh
PY=/opt/homebrew/opt/python@3.14/bin/python3.14
cd /Users/karan/Desktop/Kerala/dashboard/backend/kerala_plain
while true; do
  S=$(python3 -c "
import json,glob
J=[json.load(open(f)) for f in glob.glob('../runs/20261215-17*/job.json')]
r=sum(j['status'] in ('running','queued') for j in J); d=sum(j['status']=='done' for j in J); f=sum(j['status'] in ('failed','error') for j in J)
print(r,d,f)")
  echo "$(date +%H:%M) running/done/failed: $S"
  [[ ${S%% *} == 0 ]] && break
  sleep 60
done
echo "RUNS FINISHED $S"
$PY leftover_post.py --write 2>&1 | tail -25 && echo POST_OK || echo POST_FAIL
$PY build_combined.py 2>&1 | tail -5 && echo BUILD_OK || echo BUILD_FAIL
cd ../../frontend && npx vite build 2>&1 | tail -1 && echo CHAIN_DONE
