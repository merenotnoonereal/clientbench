import ctypes, json, os, re, shutil, subprocess, sys, time
from pathlib import Path

H = Path(__file__).parent; OUT = H / "runs"; SITE = OUT / "site"; SITE.mkdir(exist_ok=True)
CB = Path("F:/patchworkclient/java speedup/bench/cb"); APP = Path(os.environ["APPDATA"])
SCENES = ["crowd", "npc", "particles", "entity-stress", "sky", "standing-still", "terrain-walk", "terrain-flight", "world-generation"]
OC = APP / "Polyfrost/OneClient/.minecraft"; KEEP = OUT / "oneclient-options.backup"
GAMES = {"patchwork": APP / "mcl/instances/Hub test", "oneclient": OC, "optimized": APP / "mcl/instances/Hub test", "vanilla": APP / "mcl/instances/Vanilla bench"}
SAME = {"renderDistance": "32", "simulationDistance": "32", "gamma": "0.5", "pauseOnLostFocus": "false", "enableVsync": "false", "maxFps": "260"}
NOWIN = 0x08000000
args = [a for a in sys.argv[1:] if not a.startswith("--")]
opt = dict(a[2:].split("=", 1) for a in sys.argv[1:] if a.startswith("--") and "=" in a)
scenes, RUNS = opt["scenes"].split(",") if "scenes" in opt else SCENES, int(opt.get("runs", 5))
assert args and all(c in GAMES for c in args) and all(s in SCENES for s in scenes)


def ps(*a, t=400):
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", *map(str, a)], capture_output=True, text=True, creationflags=NOWIN, timeout=t)
    return r.returncode, (r.stdout + r.stderr[-300:]).strip()


def settings(game):
    f = game / "options.txt"; t = f.read_text(encoding="utf8")
    for k, v in SAME.items(): t = re.sub(rf"(?m)^{k}:.*$", f"{k}:{v}", t)
    f.write_text(t, encoding="utf8")


def valid(client, scene):
    d = SITE / f"{client}-{scene}"
    if scene == "world-generation": return RUNS if (d / "worldgen.txt").exists() else 0
    return sum(json.loads(f.read_text())["valid"] for f in d.glob("run*.json")) if d.exists() else 0


def once(client, scene):
    game = GAMES[client]; save = game / "saves/bench-scene"; start = "patchwork" if client == "optimized" else client; log = OUT / f"{start}-game.log"; label = f"{client}-{scene}"
    settings(game)
    if save.exists(): shutil.rmtree(save)
    shutil.copytree(CB / scene, save)
    pid = None
    try:
        r = subprocess.run([sys.executable, "-B", "-I", str(H / f"launch_{start}.py"), "2560", "1369"], capture_output=True, text=True, env={**os.environ, "PW_WORLD": "bench-scene", **({"PW_NOCORE": "1"} if client == "optimized" else {})})
        m = re.search(r"pid (\d+)", r.stdout)
        if not m: return "did not start: " + (r.stdout + r.stderr)[-200:]
        pid = m[1]
        for _ in range(960):
            time.sleep(0.25)
            if "joined the game" in log.read_text(encoding="utf8", errors="replace"): joined = time.time(); break
        else: return "never joined the world"
        if client == "optimized" and "Patchwork speedups" in log.read_text(encoding="utf8", errors="replace"): return "Patchwork is still loaded, not measured"
        front = ps("-File", H / "focus.ps1", "-id", pid)[1]
        if scene == "world-generation":
            for _ in range(600):
                time.sleep(1); x = log.read_text(encoding="utf8", errors="replace")
                if "World generation finished" in x: break
            res = list(dict.fromkeys(re.findall("World generation (?:warm-up|run)[^<]*? ms[)]", x)))
            if len(res) != 6: return f"only {len(res)} world generation results"
            (SITE / label).mkdir(exist_ok=True); (SITE / label / "worldgen.txt").write_text(chr(10).join(res)); return res[-1]
        hold = ["-Hold", "90"] if scene.startswith("terrain") else []
        code, out = ps("-File", H / "measure.ps1", "-Label", label, "-Id", pid, "-Now", "-Out", SITE, "-Settle", "-JoinedAt", str(int(joined * 1000)), *hold)
        shots = SITE / label; shots.mkdir(exist_ok=True)
        ps("-File", H / "shot.ps1", "-id", pid, "-out", shots / f"shot{len(list(shots.glob('run*.json')))}.png")
        fps = re.search(r"avgFps\s*:\s*([\d.]+)", out); bad = re.search(r"problems\s*:[ ]*(\S.*)", out)
        warm = re.search(r"levelled out ([\d.]+) s|not levelled out after (\d+) s", out)
        warm = f", warm-up {warm[1]} s" if warm and warm[1] else (f", not level after {warm[2]} s" if warm else "")
        return f"{fps[1] if fps else out[-200:]} FPS{warm}{' INVALID: ' + bad[1] if bad else ''} ({front})"
    finally:
        if pid: ps("-c", f"$p=Get-Process -Id {pid} -EA SilentlyContinue; if($p){{[void]$p.CloseMainWindow(); if(-not $p.WaitForExit(90000)){{$p.Kill()}}}}")
        time.sleep(5)


ctypes.windll.kernel32.SetThreadExecutionState(0x80000003)
if "oneclient" in args and not KEEP.exists(): shutil.copy(OC / "options.txt", KEEP)
busy = OUT / ".busy"; busy.touch()
try:
    tries = {}
    for rnd in range(1, RUNS + 3):
        for n, scene in enumerate(scenes):
            order = args if (rnd + n) % 2 else args[::-1]
            for client in order:
                k = (client, scene)
                if valid(*k) >= min(rnd, RUNS) or tries.get(k, 0) >= RUNS + 3: continue
                tries[k] = tries.get(k, 0) + 1
                try: res = once(client, scene)
                except Exception as e: res = repr(e)[:200]
                print(time.strftime("%H:%M"), "round", rnd, scene, client, res, flush=True)
    print("ALL DONE", {f"{c}-{s}": valid(c, s) for s in scenes for c in args}, flush=True)
finally:
    busy.unlink(missing_ok=True)
    if KEEP.exists(): shutil.copy(KEEP, OC / "options.txt"); KEEP.unlink()
    if "oneclient" in args: shutil.rmtree(OC / "saves/bench-scene", ignore_errors=True)
