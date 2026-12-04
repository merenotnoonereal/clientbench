import json, sys
from pathlib import Path
R = Path(__file__).parent / "runs"
TO = float(sys.argv.pop(1)[5:]) if sys.argv[1].startswith("--to=") else 617
for label in sys.argv[1:]:
    starts = [s * 1000 for s in json.loads((R / f"{label}.json").read_text())["loops"]]
    rows = []
    for l in open(R / f"{label}.frames.txt"):
        p = l.split()
        if len(p) != 2 or p[0] == "#": continue
        t, ns = int(p[0]), int(p[1])
        for i, s in enumerate(starts):
            x = (t - s) / 1000
            if 17 <= x < min(TO, 617) and (i + 1 == len(starts) or t < starts[i + 1]): rows.append((ns / 1e6, i + 1, x))
    big = [r for r in rows if r[0] > 30]
    print(f"\n{label}: {len(rows)} frames, over 30 ms: {len(big)}, over 100 ms: {sum(r[0] > 100 for r in rows)}, time lost in frames over 30 ms: {sum(r[0] for r in big) / 1000:.1f} s")
    for ms, i, x in sorted(rows, reverse=True)[:12]: print(f"  {ms:7.0f} ms  loop {i}  {x:5.0f} s into the clip")
