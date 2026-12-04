import json, sys
from pathlib import Path
R = Path(__file__).parent / "runs"
PARTS = {"whole": [(17, 617)], "still": [(46, 104)], "moving": [(17, 46), (104, 617)]}

if sys.argv[1].startswith("--to="):
    N = float(sys.argv.pop(1)[5:])
    PARTS = {k: [(a, min(b, N)) for a, b in v if a < N] for k, v in PARTS.items()}

def stats(ns):
    ns = sorted(ns); n = len(ns)
    if n < 100: return None
    low = ns[-max(1, n // 100):]
    return 1e9 * n / sum(ns), 1e9 * len(low) / sum(low), ns[n // 2] / 1e6, ns[int(n * .99)] / 1e6, ns[int(n * .999)] / 1e6

def load(label):
    raw = json.loads((R / f"{label}.json").read_text())
    starts = raw["loops"] if isinstance(raw, dict) and "loops" in raw else raw if isinstance(raw, list) else next(v for v in raw.values() if isinstance(v, list))
    starts = [s * 1000 if s < 1e11 else s for s in starts]
    frames, bad, gaps = [], set(), []
    for l in open(R / f"{label}.frames.txt"):
        p = l.split()
        if p[0] == "F":
            if p[3].lower() not in ("true", "1"): bad.add(int(p[1]) // 1000)
            gaps.append((int(p[1]), float(p[4])))
        elif len(p) == 2: frames.append((int(p[0]), int(p[1])))
    return starts, frames, bad, gaps

base = {}
for label in sys.argv[1:]:
    starts, frames, bad, gaps = load(label)
    print(f"\n== {label}: {len(frames)} frames, {len(starts)} loops, {len(bad)} unfocused s, worst poll gap {max(g for _, g in gaps):.0f} ms")
    print(f"{'':16}{'avg FPS':>9}{'1% low':>9}{'p50 ms':>9}{'p99 ms':>9}{'p99.9':>9}")
    for part, spans in PARTS.items():
        for i in [*range(len(starts)), None]:
            if i is not None and part != "whole": continue
            s = [starts[i]] if i is not None else starts
            sel = [ns for t, ns in frames if t // 1000 not in bad and any(a <= (t - x) / 1000 < b for x in s for a, b in spans)]
            st = stats(sel)
            if not st: continue
            name = f"{part} loop {i + 1}" if i is not None else f"{part} ALL"
            diff = f"  {100 * (st[0] / base[name] - 1):+.1f}% FPS" if name in base else ""
            if label == sys.argv[1]: base[name] = st[0]
            print(f"{name:16}{st[0]:9.1f}{st[1]:9.1f}{st[2]:9.2f}{st[3]:9.2f}{st[4]:9.2f}{diff}")
