import datetime as dt, json, re, subprocess, sys
from collections import Counter
from pathlib import Path
label, jfr, MIN = sys.argv[1], sys.argv[2], float((sys.argv + ["100"])[3]) if len(sys.argv) > 3 else 100
R = Path(__file__).parent / "runs"; J = r"C:\Program Files\Microsoft\jdk-25.0.3.9-hotspot\bin\jfr.exe"
s0 = json.loads((R / f"{label}.json").read_text())["loops"][0]
fr = [(int(p[0]) / 1000, int(p[1]) / 1e6) for p in (l.split() for l in open(R / f"{label}.frames.txt")) if len(p) == 2 and p[0] != "#"]
win = [(t - ms / 1000 - .1, t + .1, ms) for t, ms in fr if ms > MIN and t > s0 + 17]
print(f"{len(win)} freezes:", " ".join(f"{dt.datetime.fromtimestamp(b):%H:%M:%S}({ms:.0f})" for a, b, ms in win))
ev = "jdk.ExecutionSample,jdk.NativeMethodSample,jdk.JavaMonitorEnter,jdk.ThreadPark,jdk.FileRead,jdk.FileWrite,jdk.SocketRead,jdk.ThreadSleep,jdk.ClassDefine,jdk.SafepointBegin,jdk.ExecuteVMOperation,jdk.Deoptimization"
p = subprocess.Popen([J, "print", "--events", ev, "--stack-depth", "40", jfr], stdout=subprocess.PIPE, text=True, encoding="utf8", errors="replace")
day = dt.date.fromtimestamp(s0); inc, kinds, longs = Counter(), Counter(), []
e = None; stack = None
def flush():
    if not e or "t" not in e or not any(a <= e["t"] <= b for a, b, _ in win): return
    main = '"main"' in e.get("th", "") or '"Render thread"' in e.get("th", "")
    kinds[(e["k"], "render" if main else "other")] += 1
    if main and e["k"].endswith("Sample") and e["st"]: inc.update({s for s in e["st"]})
    d = re.match(r"([\d.]+) (ms|s)", e.get("dur", ""))
    if d and (float(d[1]) * (1000 if d[2] == "s" else 1)) > 60 and (main or "Safepoint" in e["k"] or "VMOp" in e["k"]): longs.append((e["k"], e["dur"], e.get("op", ""), e["st"][:5]))
for l in p.stdout:
    s = l.strip()
    if s.startswith("jdk.") and s.endswith("{"): flush(); e = {"k": s.split()[0], "st": []}; stack = None
    elif e is None: continue
    elif s.startswith("startTime = "):
        h = dt.datetime.combine(day, dt.time.fromisoformat(s[12:24])); e["t"] = h.timestamp()
    elif s.startswith("duration = "): e["dur"] = s[11:]
    elif s.startswith("operation = "): e["op"] = s[12:]
    elif s.startswith(("sampledThread", "eventThread")): e["th"] = s
    elif s.startswith("stackTrace = ["): stack = True
    elif stack and s.startswith("]"): stack = None
    elif stack:
        m = re.match(r"([\w.$/<>]+)\(", s)
        if m: e["st"].append(".".join(m[1].split(".")[-2:]))
flush()
print(dict(kinds)); n = kinds.get(("jdk.ExecutionSample", "render"), 0) + kinds.get(("jdk.NativeMethodSample", "render"), 0)
print("\nrender thread samples in freezes:", n); [print(f"{100 * c / max(1, n):5.1f}%  {m}") for m, c in inc.most_common(45) if c < n]
print("\nlong waits:"); [print(" ", x) for x in longs[:15]]
