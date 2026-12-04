#!/bin/bash
cd /c/Users/merenotnoonereal/clientbench; tag=$1; o=(); p=()
for i in $(seq 1 "$2"); do
  if (( i % 2 )); then order="oneclient patchwork"; else order="patchwork oneclient"; fi
  for c in $order; do
    l="$tag-${c:0:2}$i"; bash bench.sh $c "$l" 172 2 > /dev/null; sleep 10
    if [ $c = oneclient ]; then o+=("$l"); else p+=("$l"); cp runs/patchwork-game.log "runs/$l-game.log"; fi
  done
done
python -B -I analyse.py --to=145 "${o[@]}" "${p[@]}"
python -B -I hitches.py "${o[@]}" "${p[@]}" | grep frames,
