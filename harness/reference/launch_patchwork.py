import os, re, shutil, subprocess, sys
from pathlib import Path
import ctypes as _c
class _M(_c.Structure): _fields_ = [("l", _c.c_ulong), ("load", _c.c_ulong)] + [(k, _c.c_ulonglong) for k in ("tp", "ap", "tc", "ac", "tv", "av", "x")]
_m = _M(); _m.l = _c.sizeof(_m); _c.windll.kernel32.GlobalMemoryStatusEx(_c.byref(_m))
if min(_m.ap, _m.ac) < 6 * 2**30 and "--dry" not in sys.argv: sys.exit(f"not enough free memory to start the game: {_m.ap / 2**30:.1f} GB RAM, {_m.ac / 2**30:.1f} GB commit")
if "--dry" not in sys.argv:
    import time as _t
    for _d in (1, -1): _c.windll.user32.mouse_event(1, _d, 0, 0, 0)
    _t.sleep(4)
M = Path(os.environ["APPDATA"]) / "mcl"; D = M / "instances" / "Hub test"; C = M / "cache" / "speedups"
l = Path(r"F:\javaspeedup\taskA\cmdline-D.txt").read_text(encoding="utf8").strip().replace("Void test D", "Hub test")
core = Path(os.environ["PW_CORE"]) if "PW_CORE" in os.environ else max(C.glob("patchwork-core-*.jar"), key=lambda p: p.stat().st_mtime)
l, n = re.subn(r"-javaagent:\S+patchwork-core-[0-9a-f]+\.jar", lambda m: f"-javaagent:{core}", l); assert n == 1
l, n = re.subn(r"-Dfabric\.addMods=", lambda m: f"-Dfabric.addMods={next(C.glob('sodium-*.jar'))};", l); assert n == 1
l = l.replace("-Dentitykeepsake.author_name_color=true ", "")
for d in ("gc", "natives/java", "natives/jna", "natives/lwjgl", "natives/netty"): (D / ".mcl" / d).mkdir(parents=True, exist_ok=True)
opt = D / "options.txt"; b = os.environ.get("PW_BACKEND", "opengl")
t, n = re.subn(r'(?m)^preferredGraphicsBackend:.*$', f'preferredGraphicsBackend:"{b}"', opt.read_text(encoding="utf8")); assert n == 1
opt.write_text(t, encoding="utf8")
extra = os.environ.get("PW_JVM", "")
if extra: l, n = re.subn(r"-javaagent:", lambda m: extra + " -javaagent:", l, count=1); assert n == 1
if os.environ.get("PW_NOCORE"): l, n = re.subn(rf"-javaagent:{re.escape(str(core))} ", "", l); assert n == 1, "Patchwork was not removed"
join = f"--quickPlaySingleplayer {os.environ['PW_WORLD']}" if "PW_WORLD" in os.environ else "--quickPlayMultiplayer 127.0.0.1:25599"
l += f" {join} --width {sys.argv[1]} --height {sys.argv[2]}"
log = open(Path(__file__).parent / "runs" / "patchwork-game.log", "w")
if os.environ.get("PW_STDOUT") == "null": log = subprocess.DEVNULL
print(core.name, "pid", subprocess.Popen(l, cwd=D, stdout=log, stderr=subprocess.STDOUT).pid)
