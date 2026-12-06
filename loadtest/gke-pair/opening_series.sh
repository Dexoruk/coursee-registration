#!/bin/bash
# Two rounds of the four setups in alternating order (about 2 hours on GKE).
set -e
cd "$(dirname "$0")"
for spec in "01 c8" "01 f2" "01 fh" "01 f6" "02 f6" "02 fh" "02 f2" "02 c8"; do
  set -- $spec
  echo "$(date +%H:%M:%S) START round $1 mode $2"
  python3 -u opening_run.py "$1" "$2" > "opening-$1-$2.log" 2>&1
  grep -E "final" "opening-$1-$2.log" | tail -1
done
