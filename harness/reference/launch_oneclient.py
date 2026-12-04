import hashlib, json, os, re, subprocess, sys
from pathlib import Path
import ctypes as _c
class _M(_c.Structure): _fields_ = [("l", _c.c_ulong), ("load", _c.c_ulong)] + [(k, _c.c_ulonglong) for k in ("tp", "ap", "tc", "ac", "tv", "av", "x")]
_m = _M(); _m.l = _c.sizeof(_m); _c.windll.kernel32.GlobalMemoryStatusEx(_c.byref(_m))
if min(_m.ap, _m.ac) < 6 * 2**30 and "--dry" not in sys.argv: sys.exit(f"not enough free memory to start the game: {_m.ap / 2**30:.1f} GB RAM, {_m.ac / 2**30:.1f} GB commit")
if "--dry" not in sys.argv:
    import time as _t
    for _d in (1, -1): _c.windll.user32.mouse_event(1, _d, 0, 0, 0)
    _t.sleep(4)
HERE = Path(__file__).parent
O = Path(os.environ["APPDATA"]) / "Polyfrost/OneClient"
saved = HERE / "oneclient-cmd.json"

if saved.exists():
    a = json.loads(saved.read_text(encoding="utf8"))
else:
    with open(O / "clusters/26.3 Fabric/cluster-output.log", encoding="utf8", errors="replace") as f:
        line = next(l for l in f if l.startswith("Command: "))
    a = [x.replace("''", "'") for x in re.findall(r"'((?:[^']|'')*)'", line)]
    name = "HubTest"
    h = bytearray(hashlib.md5(f"OfflinePlayer:{name}".encode()).digest())
    h[6] = h[6] & 0x0F | 0x30; h[8] = h[8] & 0x3F | 0x80
    for k, v in {"--username": name, "--uuid": h.hex(), "--accessToken": "0", "--clientId": "0", "--xuid": "0"}.items():
        a[a.index(k) + 1] = v
    a = [x.replace("[censored]", Path.home().name) for x in a]
    saved.write_text(json.dumps(a, indent=1), encoding="utf8")

a[a.index("--width") + 1], a[a.index("--height") + 1] = sys.argv[1:3]
a += ["--quickPlaySingleplayer", os.environ["PW_WORLD"]] if "PW_WORLD" in os.environ else ["--quickPlayMultiplayer", "127.0.0.1:25599"]
cp = a[a.index("-cp") + 1].split(";")
missing = [p for p in [a[0], *cp] if not Path(p).exists()]
assert not missing, f"missing files: {missing[:5]}"
if "--dry" in sys.argv:
    print("ok:", len(cp), "jars, all present"); sys.exit()
log = open(HERE / "runs" / "oneclient-game.log", "w")
print("oneclient pid", subprocess.Popen(a, cwd=O / ".minecraft", stdout=log, stderr=subprocess.STDOUT).pid)
