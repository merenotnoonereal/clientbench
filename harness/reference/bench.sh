#!/bin/bash
cd /c/Users/merenotnoonereal/clientbench
client=$1; label=$2; end=${3:-648}; loops=${4:-3}
ps1() { powershell -NoProfile -ExecutionPolicy Bypass -File "$@"; }
close() { powershell -NoProfile -c "\$p=Get-Process -Id $1 -ErrorAction SilentlyContinue; if(\$p){[void]\$p.CloseMainWindow(); if(\$p.WaitForExit(60000)){'closed'}else{\$p.Kill(); 'had to force close'}}"; }
[ -e "runs/$label.frames.txt" ] && { echo "runs/$label already exists, pick another label"; exit 1; }

touch runs/.busy; trap 'rm -f runs/.busy' EXIT
python -B -I runner.py "$label" "$end" "$loops" > "runs/$label.out" 2>&1 &
R=$!
until grep -q READY "runs/$label.out"; do sleep 1; kill -0 $R 2>/dev/null || { cat "runs/$label.out"; exit 1; }; done
out=$(python -B -I "launch_$client.py" 2560 1369 2>&1); echo "$out"
pid=$(grep -oP 'pid \K[0-9]+' <<< "$out")
[ -z "$pid" ] && { kill $R; exit 1; }
for i in $(seq 1 300); do
  grep -q "loop 1 started" "runs/$label.out" && break
  powershell -NoProfile -c "exit [int](-not (Get-Process -Id $pid -ErrorAction SilentlyContinue))" || break
  sleep 1
done
if ! grep -q "loop 1 started" "runs/$label.out"; then
  echo "FAILED: never got into the world"; ps1 shot.ps1 -id "$pid" -out "C:/Users/merenotnoonereal/clientbench/runs/$label.png"
  cat "runs/$label.out"; tail -30 "runs/$client-game.log" | cut -c1-300; kill $R; close "$pid"; exit 1
fi
ps1 focus.ps1 -id "$pid"
sleep 45
ps1 shot.ps1 -id "$pid" -out "C:/Users/merenotnoonereal/clientbench/runs/$label.png"
timeout $((loops * 700 + 300)) tail --pid=$R -f /dev/null
kill $R 2>/dev/null
[ -n "$NO_WAIT" ] || sleep 12
close "$pid"
cat "runs/$label.out"
