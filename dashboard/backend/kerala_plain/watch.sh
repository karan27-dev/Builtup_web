#!/bin/zsh
# re-run verifier scoring + 300 m grid + ranking every 15 min until the batch driver has finished
OUT=/Users/karan/Desktop/Kerala/dashboard/backend/kerala_plain/drive.log
while true; do
  /opt/homebrew/opt/python@3.14/bin/python3.14 /Users/karan/Desktop/Kerala/dashboard/backend/kerala_plain/aggregate.py 2>&1 | tail -1
  grep -q "ALL DONE" $OUT && { /opt/homebrew/opt/python@3.14/bin/python3.14 /Users/karan/Desktop/Kerala/dashboard/backend/kerala_plain/aggregate.py 2>&1 | tail -1; echo FINISHED; break; }
  sleep 900
done
