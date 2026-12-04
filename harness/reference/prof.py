import json, re, subprocess, sys, time
from collections import Counter
from pathlib import Path
label, rows = sys.argv[1], int((sys.argv + ["45"])[2]) if len(sys.argv) > 2 else 45
jfr = r"C:\Program Files\Microsoft\jdk-25.0.3.9-hotspot\bin\jfr.exe"
p = subprocess.Popen([jfr, "print", "--events", "jdk.ExecutionSample,jdk.NativeMethodSample", "--stack-depth", "64",
                      str(Path(__file__).parent / "runs" / f"{label}.jfr")], stdout=subprocess.PIPE, text=True, encoding="utf8", errors="replace")
inc, self_, kinds, total = Counter(), Counter(), Counter(), 0
thread = kind = None; stack = None; ok = False
begin = time.strftime("%H:%M:%S", time.localtime(json.loads((Path(__file__).parent / "runs" / f"{label}.json").read_text())["loops"][0] + 17))
for l in p.stdout:
    s = l.strip()
    if s.startswith("jdk.") and s.endswith("{"): kind, thread, stack = s.split()[0], None, None
    elif s.startswith("startTime = "): ok = s[12:20] >= begin
    elif s.startswith("sampledThread"): thread = s
    elif s.startswith("stackTrace = ["): stack = []
    elif stack is not None and s.startswith("]"):
        if ok and thread and ('"Render thread"' in thread or '"main"' in thread) and stack:
            total += 1; kinds[kind] += 1; self_[stack[0]] += 1; inc.update(set(stack))
        stack = None
    elif stack is not None and s and s != "...":
        m = re.match(r"([\w.$/<>]+)\(", s)
        if m: stack.append(".".join(m[1].split(".")[-2:]))
print(f"{label}: {total} render-thread samples, {dict(kinds)}")
print("\nINCLUSIVE"); [print(f"{100 * n / total:5.1f}%  {m}") for m, n in inc.most_common(rows)]
print("\nSELF"); [print(f"{100 * n / total:5.1f}%  {m}") for m, n in self_.most_common(25)]
