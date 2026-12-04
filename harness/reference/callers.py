import json, re, subprocess, sys, time
from collections import Counter
from pathlib import Path
label, want = sys.argv[1], sys.argv[2:]
H = Path(__file__).parent
begin = time.strftime("%H:%M:%S", time.localtime(json.loads((H / "runs" / f"{label}.json").read_text())["loops"][0] + 17))
p = subprocess.Popen([r"C:\Program Files\Microsoft\jdk-25.0.3.9-hotspot\bin\jfr.exe", "print", "--events", "jdk.ExecutionSample,jdk.NativeMethodSample",
                      "--stack-depth", "64", str(H / "runs" / f"{label}.jfr")], stdout=subprocess.PIPE, text=True, encoding="utf8", errors="replace")
res = {w: Counter() for w in want}; total = 0; stack = None; ok = th = False
for l in p.stdout:
    s = l.strip()
    if s.startswith("jdk.") and s.endswith("{"): stack = None; th = False
    elif s.startswith("startTime = "): ok = s[12:20] >= begin
    elif s.startswith("sampledThread"): th = '"Render thread"' in s or '"main"' in s
    elif s.startswith("stackTrace = ["): stack = []
    elif stack is not None and s.startswith("]"):
        if ok and th and stack:
            total += 1
            for w in want:
                if w in stack: i = stack.index(w); res[w][" < ".join(stack[i + 1:i + 4])] += 1
        stack = None
    elif stack is not None:
        m = re.match(r"([\w.$/<>]+)\(", s)
        if m: stack.append(".".join(m[1].split(".")[-2:]))
for w, c in res.items():
    print(f"\n{w}: {100 * sum(c.values()) / total:.1f}%")
    for k, n in c.most_common(7): print(f"  {100 * n / total:4.1f}%  {k}")
